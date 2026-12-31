import csv
from dataclasses import asdict
import json
from pathlib import Path
import shutil
import subprocess
import time

import cv2
from app.comportamento import Analisador, Configuracao

RAIZ = Path(__file__).resolve().parents[1]
CLASSES = [0, 1, 2, 3, 5, 7, 24, 26, 28, 39, 56]


def analisar_video(origem, destino, config=None, progresso=None, modelo=None):
    from ultralytics import YOLO
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    config = config or Configuracao()
    pesos = Path(modelo) if modelo else RAIZ/'modelos'/'yolov8n.pt'
    pesos.parent.mkdir(parents=True, exist_ok=True)
    detector = YOLO(str(pesos))  # Instância isolada: IDs não vazam entre vídeos.
    captura = cv2.VideoCapture(str(origem))
    if not captura.isOpened():
        raise ValueError('Não foi possível abrir o vídeo. Envie MP4, AVI ou MOV válido.')
    fps = captura.get(cv2.CAP_PROP_FPS)
    largura, altura = int(captura.get(3)), int(captura.get(4))
    total = int(captura.get(cv2.CAP_PROP_FRAME_COUNT))
    if not 1 <= fps <= 240 or not largura or not altura:
        captura.release()
        raise ValueError('Metadados de vídeo inválidos (FPS ou dimensões).')
    fator = min(1, 960/largura)
    tamanho = (int(largura*fator)//2*2, int(altura*fator)//2*2)
    bruto = destino/'anotado_bruto.mp4'
    escritor = cv2.VideoWriter(str(bruto), cv2.VideoWriter_fourcc(*'mp4v'), fps, tamanho)
    if not escritor.isOpened():
        captura.release()
        raise RuntimeError('Codec MP4 indisponível no OpenCV.')
    motor = Analisador(config)
    inicio = time.perf_counter()
    indice = 0
    pico = 0
    cena = 0
    mini_anterior = None
    try:
        with (destino/'trajetorias.csv').open('w', newline='', encoding='utf-8') as arquivo:
            csvout = csv.writer(arquivo)
            csvout.writerow(['frame', 'tempo_s', 'id', 'classe', 'confianca', 'x1', 'y1', 'x2', 'y2', 'atividade', 'velocidade_alturas_s'])
            while True:
                ok, frame = captura.read()
                if not ok:
                    break
                frame = cv2.resize(frame, tamanho)
                tempo = indice/fps
                mini = cv2.resize(frame, (64,36))
                # Diferença global: heurística de corte, não detector semântico de cenas.
                if mini_anterior is not None and cv2.absdiff(mini, mini_anterior).mean()/255 > 0.22:
                    cena += 1
                    motor.nova_cena(tempo)
                    if detector.predictor is not None:
                        for tracker in getattr(detector.predictor, 'trackers', []):
                            tracker.reset()
                mini_anterior = mini
                resultado = detector.track(frame, persist=True, tracker='bytetrack.yaml', classes=CLASSES,
                                           conf=0.25, imgsz=640, verbose=False)[0]
                caixas = resultado.boxes
                simultaneos = 0
                if caixas is not None and caixas.id is not None:
                    for caixa, ident, classe, confianca in zip(caixas.xyxy.cpu().tolist(), caixas.id.int().cpu().tolist(),
                                                              caixas.cls.int().cpu().tolist(), caixas.conf.cpu().tolist()):
                        nome = resultado.names[classe]
                        ident += cena*100000
                        simultaneos += nome == 'person'
                        atividade, velocidade = motor.observar(ident, nome, caixa, tempo)
                        csvout.writerow([indice, round(tempo, 3), ident, nome, round(confianca, 4), *[round(v, 2) for v in caixa], atividade, round(velocidade, 4)])
                        x1, y1, x2, y2 = map(int, caixa)
                        cor = (50, 170, 245) if velocidade >= config.corrida else (180, 210, 50)
                        cv2.rectangle(frame, (x1,y1), (x2,y2), cor, 2)
                        cv2.putText(frame, f'#{ident} {nome} {atividade} {velocidade:.2f}', (x1,max(18,y1-7)), cv2.FONT_HERSHEY_SIMPLEX, .45, cor, 1)
                        pontos = motor.trilhas[ident].pontos[-60:]
                        for a,b in zip(pontos,pontos[1:]):
                            if b[0]-a[0] <= config.lacuna_maxima:
                                cv2.line(frame,(int(a[1]),int(a[2])),(int(b[1]),int(b[2])),cor,2)
                pico = max(pico, simultaneos)
                cv2.putText(frame, f'{tempo:.1f}s | Pessoas: {simultaneos} | Alertas: {len(motor.eventos)}', (15,25), cv2.FONT_HERSHEY_SIMPLEX,.6,(255,255,255),2)
                escritor.write(frame)
                indice += 1
                if progresso and indice % 15 == 0:
                    progresso(min(99, int(indice/max(total,1)*100)))
    finally:
        captura.release()
        escritor.release()
    if indice == 0:
        raise ValueError('Vídeo sem frames decodificáveis.')
    saida = destino/'anotado.mp4'
    ffmpeg = shutil.which('ffmpeg')
    if not ffmpeg:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    codec = 'mp4v'
    if ffmpeg:
        conversao = subprocess.run([ffmpeg,'-y','-loglevel','error','-i',str(bruto),'-an','-c:v','libx264','-pix_fmt','yuv420p','-movflags','+faststart',str(saida)], capture_output=True)
        if conversao.returncode == 0:
            bruto.unlink()
            codec = 'h264'
        else:
            bruto.replace(saida)
    else:
        bruto.replace(saida)
    resumo = motor.resumo()
    resumo.update({'arquivo': Path(origem).name, 'frames': indice, 'fps': fps, 'duracao_s': round(indice/fps,3),
                   'processamento_s': round(time.perf_counter()-inicio,2), 'pico_pessoas': pico,
                   'configuracao': asdict(config), 'modelo': pesos.name, 'codec_saida': codec, 'cenas': cena+1,
                   'insights': insights(resumo)})
    (destino/'relatorio.json').write_text(json.dumps(resumo,ensure_ascii=False,indent=2), encoding='utf-8')
    with (destino/'eventos.csv').open('w',newline='',encoding='utf-8') as arq:
        writer = csv.DictWriter(arq,fieldnames=['tempo_s','id','classe','tipo','severidade','velocidade'])
        writer.writeheader()
        writer.writerows(resumo['eventos'])
    linhas = ['# Relatório de circulação', '', f"Duração analisada: {resumo['duracao_s']} s; {indice} frames.",
              f"Qtd. pessoas (estimativa por rastreamento): {resumo['pessoas_unicas']}; pico simultâneo: {pico}; qtd. alertas: {len(motor.eventos)}.", '', '## Insights', *['- '+v for v in resumo['insights']],
              '', '## Atividades (soma de segundos por elemento)', *[f'- {k}: {v:.2f} s' for k,v in resumo['atividades_segundos'].items()],
              '', '## Alertas', '| Tempo (s) | ID | Evento | Severidade |','|---|---|---|---|',
              *[f"| {e['tempo_s']} | {e['id']} | {e['tipo']} | {e['severidade']} |" for e in motor.eventos],
              '', '## Limitações', 'Atividades são proxies cinemáticos, não reconhecimento semântico. IDs podem se fragmentar após oclusões. Não há reconhecimento de identidade, emoções ou caretas. Velocidade não está em m/s. Alertas exigem revisão humana. A saída não contém áudio.',
              '', '## Configuração', '```json', json.dumps(asdict(config),indent=2), '```']
    (destino/'relatorio.md').write_text('\n'.join(linhas),encoding='utf-8')
    return resumo


def insights(resumo):
    texto = []
    atividades = resumo['atividades_segundos']
    if atividades:
        texto.append(f"Atividade mais observada: {max(atividades,key=atividades.get)} (tempo acumulado por elemento).")
    else:
        texto.append('Amostras insuficientes para estimar atividades; tente um vídeo mais longo com elementos visíveis.')
    confiaveis = sum(bool(c['padrao'] and c['padrao']['direcao_confiavel']) for c in resumo['padroes_cenas'])
    if confiaveis:
        texto.append(f'Direção predominante estimada em {confiaveis} trecho(s). Contrafluxo só é avaliado se o trecho continuar além da janela de calibração.')
    else:
        texto.append('Sem direção predominante confiável na calibração; contrafluxo não foi avaliado.')
    texto.append(f"Foram emitidos {len(resumo['eventos'])} alertas com intervalo mínimo por ID e tipo; alertas não equivalem ao número de incidentes.")
    return texto
