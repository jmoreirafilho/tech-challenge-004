"""Regras temporais explicáveis; velocidades em alturas de caixa por segundo."""
from collections import Counter
from dataclasses import dataclass, field
import math
import statistics


@dataclass
class Configuracao:
    parado: float = 0.12
    corrida: float = 1.5
    brusco: float = 3.0
    permanencia: float = 10.0
    calibracao: float = 5.0
    intervalo_alerta: float = 5.0
    janela: float = 0.5
    lacuna_maxima: float = 1.0


@dataclass
class Trilha:
    classe: str
    pontos: list = field(default_factory=list)
    atividades: Counter = field(default_factory=Counter)
    segundos: Counter = field(default_factory=Counter)
    inicio_parado: float | None = None
    ultimo_alerta: dict = field(default_factory=dict)
    velocidade: float = 0.0
    observado: float = 0.0
    inicio_segmento: float = 0.0


class Analisador:
    def __init__(self, config=None):
        self.config = config or Configuracao()
        self.trilhas = {}
        self.eventos = []
        self.amostras_fluxo = []
        self.baseline = None
        self.inicio_cena = 0.0
        self.padroes_cenas = []

    def nova_cena(self, tempo):
        self.congelar_fluxo()
        self.padroes_cenas.append({'inicio_s': self.inicio_cena, 'fim_s': tempo, 'padrao': self.baseline})
        self.inicio_cena = tempo
        self.baseline = None
        self.amostras_fluxo = []

    def observar(self, identificador, classe, caixa, tempo):
        c = self.config
        trilha = self.trilhas.setdefault(identificador, Trilha(classe))
        x1, y1, x2, y2 = caixa
        x, y, altura = (x1+x2)/2, y2, max(y2-y1, 1)
        ponto = (tempo, x, y, altura)
        anterior = trilha.pontos[-1] if trilha.pontos else None
        if anterior and tempo <= anterior[0]:
            raise ValueError('Timestamps devem ser crescentes por trilha.')
        continua = anterior is not None and tempo-anterior[0] <= c.lacuna_maxima
        if not continua:
            trilha.inicio_parado = None
            trilha.inicio_segmento = tempo
        recentes = [p for p in trilha.pontos if p[0] >= trilha.inicio_segmento and c.janela <= tempo-p[0] <= c.janela+c.lacuna_maxima]
        base = recentes[-1] if recentes and continua else None
        atividade = 'aquecendo'
        velocidade = 0.0
        dx = dy = 0.0
        if base:
            dt = tempo-base[0]
            escala = (altura+base[3])/2
            dx, dy = (x-base[1])/escala/dt, (y-base[2])/escala/dt
            velocidade = math.hypot(dx, dy)
            atividade = 'parado' if velocidade < c.parado else ('correndo' if velocidade >= c.corrida else 'andando')
            if classe != 'person':
                atividade = 'parado' if velocidade < c.parado else 'em_movimento'
            trilha.segundos[atividade] += tempo-anterior[0]
            trilha.observado += tempo-anterior[0]
            if atividade == 'parado':
                if trilha.inicio_parado is None:
                    trilha.inicio_parado = tempo
                if tempo-trilha.inicio_parado >= c.permanencia:
                    self.alertar(trilha, identificador, tempo, 'permanencia_prolongada', 'baixa', velocidade)
            else:
                trilha.inicio_parado = None
            if velocidade >= c.brusco:
                self.alertar(trilha, identificador, tempo, 'movimento_brusco', 'alta', velocidade)
            elif atividade == 'correndo':
                self.alertar(trilha, identificador, tempo, 'corrida', 'media', velocidade)
            if classe == 'person' and velocidade >= c.parado:
                if tempo-self.inicio_cena <= c.calibracao:
                    self.amostras_fluxo.append((dx, dy, velocidade))
                elif self.baseline is None:
                    self.congelar_fluxo()
                if tempo-self.inicio_cena > c.calibracao and self.baseline and self.baseline['direcao_confiavel']:
                    bx, by = self.baseline['direcao']
                    if (dx*bx+dy*by)/velocidade < -0.6:
                        self.alertar(trilha, identificador, tempo, 'contrafluxo', 'media', velocidade)
        trilha.velocidade = velocidade
        trilha.atividades[atividade] += 1
        trilha.pontos.append(ponto)
        return atividade, velocidade

    def congelar_fluxo(self):
        dados = self.amostras_fluxo
        if len(dados) < 10:
            return
        ux = statistics.mean(x/v for x, y, v in dados)
        uy = statistics.mean(y/v for x, y, v in dados)
        forca = math.hypot(ux, uy)
        velocidades = [v for _, _, v in dados]
        mediana = statistics.median(velocidades)
        self.baseline = {'amostras': len(dados), 'velocidade_mediana': mediana,
                         'desvio_absoluto_mediano': statistics.median(abs(v-mediana) for v in velocidades),
                         'coerencia': forca, 'direcao_confiavel': forca >= 0.7,
                         'direcao': [ux/max(forca, 1e-9), uy/max(forca, 1e-9)]}

    def alertar(self, trilha, identificador, tempo, tipo, severidade, velocidade):
        if tempo-trilha.ultimo_alerta.get(tipo, -math.inf) < self.config.intervalo_alerta:
            return
        trilha.ultimo_alerta[tipo] = tempo
        self.eventos.append({'tempo_s': round(tempo, 3), 'id': identificador, 'classe': trilha.classe,
                             'tipo': tipo, 'severidade': severidade, 'velocidade': round(velocidade, 4)})

    def resumo(self):
        self.congelar_fluxo()
        segundos = Counter()
        for t in self.trilhas.values():
            segundos.update(t.segundos)
        pessoas = Counter()
        objetos = Counter()
        for t in self.trilhas.values():
            (pessoas if t.classe == 'person' else objetos).update(t.segundos)
        contagens = Counter(e['tipo'] for e in self.eventos)
        c = self.config
        catalogo = [
            {'tipo': 'permanencia_prolongada', 'nome': 'Permanência prolongada', 'severidade': 'baixa',
             'regra': f'Pessoa ou objeto parado por pelo menos {c.permanencia:g} segundos.'},
            {'tipo': 'corrida', 'nome': 'Corrida', 'severidade': 'media',
             'regra': f'Pessoa com velocidade relativa de {c.corrida:g} até menos de {c.brusco:g} alturas de caixa/s.'},
            {'tipo': 'movimento_brusco', 'nome': 'Movimento brusco', 'severidade': 'alta',
             'regra': f'Pessoa ou objeto com velocidade relativa de pelo menos {c.brusco:g} alturas de caixa/s.'},
            {'tipo': 'contrafluxo', 'nome': 'Contrafluxo', 'severidade': 'media',
             'regra': f'Pessoa em direção contrária ao fluxo predominante, após {c.calibracao:g} segundos de calibração e com direção confiável.'},
        ]
        for alerta in catalogo:
            alerta['quantidade'] = contagens[alerta['tipo']]
        return {'elementos_unicos': len(self.trilhas),
                'pessoas_unicas': sum(t.classe == 'person' for t in self.trilhas.values()),
                'classes': dict(Counter(t.classe for t in self.trilhas.values())),
                'atividades_segundos': {k: round(v, 3) for k, v in segundos.items()},
                'atividades_pessoas_segundos': {k: round(pessoas[k], 3) for k in ('parado', 'andando', 'correndo')},
                'atividades_objetos_segundos': {k: round(objetos[k], 3) for k in ('parado', 'em_movimento')},
                'catalogo_alertas': catalogo,
                'severidades': {k: sum(e['severidade'] == k for e in self.eventos) for k in ('baixa', 'media', 'alta')},
                'padrao_fluxo': self.baseline,
                'padroes_cenas': self.padroes_cenas + [{'inicio_s': self.inicio_cena, 'padrao': self.baseline}],
                'eventos': self.eventos}
