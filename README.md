# Tech Challenge - Módulo 4 (Substitutivo)

- **Autor:** José Airton Moreira Filho
- **Projeto:** Observa — Monitoramento de circulação de pessoas e objetos em ambientes com câmera fixa

## Vídeo do Projeto

> https://youtu.be/2OMKKCPtbOg

## Repositório GIT

> https://github.com/jmoreirafilho/tech-challenge-004

## Descrição do Projeto

Aplicação que recebe um vídeo, detecta pessoas e objetos com **YOLOv8n pré-treinado em COCO**, mantém IDs com **ByteTrack** e estima atividades por regras temporais explicáveis. Produz vídeo anotado, trajetórias, alertas por severidade e relatório automático. Não exige LLM, chave de API ou treinamento de um modelo novo.

O projeto segue a organização dos trabalhos anteriores: módulos Python em `app/`, FastAPI, frontend separado, execução local/Docker e documentação em português. O enunciado substitutivo foi implementado de forma independente do projeto 004 original.

## Estrutura do Projeto

- `app/` → módulos Python do sistema.
- `app/comportamento.py` → regras, histórico, calibração e severidade.
- `app/video.py` → inferência, rastreamento, anotação e relatórios.
- `app/api.py` → upload, tarefa em segundo plano e consulta de resultados.
- `frontend/` → HTML, CSS e JavaScript sem dependência de CDN.
- `tests/` → testes de regras e API.
- `dados/videos/` → entradas locais, não versionadas.
- `modelos/` → pesos baixados, não versionados.
- `resultados/` → saídas geradas, não versionadas.
- `main.py` → inicialização da aplicação.
- `analisar.py` → análise de vídeos pela linha de comando.
- `baixar_video.py` → download do vídeo de referência.

## Atividades e Anomalias Detectadas

As atividades são **estimativas cinemáticas** pelo deslocamento do centro inferior da caixa em uma janela de 0,5 segundo, dividido pela altura média da caixa e pelo tempo. Unidade: alturas de caixa por segundo. Não são velocidades físicas em m/s e não comprovam a ação humana de correr.

| Elemento | Atividade | Regra padrão |
|---|---|---|
| Pessoa | parado | velocidade < 0,12 |
| Pessoa | andando | 0,12 ≤ velocidade < 1,5 |
| Pessoa | correndo | velocidade ≥ 1,5 |
| Objeto | parado / em movimento | limite 0,12 |
| Qualquer | aquecendo | ainda sem histórico temporal suficiente |

| Alerta | Severidade | Regra padrão |
|---|---|---|
| Permanência prolongada | baixa | parado por pelo menos 10 segundos |
| Corrida | média | pessoa com velocidade ≥ 1,5 e < 3 |
| Movimento brusco | alta | velocidade ≥ 3 |
| Contrafluxo | média | movimento contrário à direção predominante calibrada |

Nos primeiros 5 segundos **de cada cena**, o sistema coleta velocidades e direções das pessoas em movimento. Com pelo menos 10 amostras e coerência direcional ≥ 0,7, congela uma direção esperada. Depois desse período, produto escalar normalizado < -0,6 indica contrafluxo. Sem evidência suficiente, não emite esse tipo de alerta. Mediana da velocidade e desvio absoluto mediano também são registrados para descrever o fluxo observado. Esses limites são heurísticos e devem ser ajustados ao ambiente.

Um mesmo ID/tipo de alerta tem intervalo mínimo de 5 segundos. Alertas repetidos não equivalem a incidentes independentes. Em lacunas maiores que 1 segundo, a permanência e a estimação de movimento são reiniciadas. Cortes visuais abruptos reiniciam ByteTrack, a calibração e o espaço de IDs; a detecção de cortes é uma heurística de diferença global de imagem.

## Modelo Utilizado

O projeto utiliza **YOLOv8n pré-treinado em COCO**, com rastreamento **ByteTrack**. Não há treinamento próprio neste projeto; métricas de acurácia exigem anotações de referência para avaliação.

## Como Executar Sem Docker

### Pré-requisitos

Python 3.10 ou 3.11 recomendado.

### Passos

1. Crie o ambiente virtual:

```powershell
python -m venv .venv
```

2. Instale as dependências:

```powershell
.\.venv\Scripts\python -m pip install -r requirements.txt
```

3. Rode a aplicação:

```powershell
.\.venv\Scripts\python main.py
```

Acesse **http://localhost:8000**. Escolha um vídeo e clique em **Analisar vídeo**. Cada visita começa pelo upload, sem vídeo pré-analisado ou recuperação automática da análise anterior. Os resultados ficam na própria tela, em abas. A documentação interativa da API está em `/docs`.

O primeiro processamento baixa aproximadamente 6 MB dos pesos `yolov8n.pt` para `modelos/`. Depois disso, a análise funciona sem conexão. O FFmpeg incluído por `imageio-ffmpeg` converte a saída para H.264 reproduzível no navegador. Uma análise por vez; CPU é suficiente, mas o tempo varia com duração, hardware e quantidade de elementos.

## Como Executar Com Docker

```powershell
docker build -t tech-challenge-004-sub .
docker run --rm -p 8000:8000 -v "${PWD}/resultados:/app/resultados" -v "${PWD}/modelos:/app/modelos" tech-challenge-004-sub
```

## Análise pela Linha de Comando

```powershell
.\.venv\Scripts\python baixar_video.py
.\.venv\Scripts\python analisar.py dados/videos/referencia_fiap.mp4 --saida resultados/referencia_fiap
```

O download usa o link do PDF e depende das permissões/quota do Google Drive. Alternativamente, baixe pelo navegador e coloque o arquivo em `dados/videos/`.

O vídeo de referência pode ser enviado manualmente pela interface como qualquer outro vídeo. Resultados produzidos pela CLI não são oferecidos como exemplo pré-analisado na página inicial.

Para usar qualquer vídeo local e ajustar tempos:

```powershell
.\.venv\Scripts\python analisar.py caminho/video.mp4 --calibracao 5 --permanencia 10 --saida resultados/meu_video
```

## Endpoints da API

| Método | Endpoint | Descrição |
|---|---|---|
| POST | `/api/analises` | Multipart `video`; retorna HTTP 202 e ID |
| GET | `/api/analises/{id}` | Estado, progresso e resumo |
| GET | `/api/analises/{id}/arquivos/{nome}` | Artefato interno permitido |
| GET | `/api/analises/{id}/trajetorias?pagina=1` | Trajetórias paginadas para consulta na tela |

## Decisões de Engenharia

- **YOLOv8n pré-treinado em COCO:** detecta pessoas e objetos sem treinamento de um modelo novo neste projeto.
- **ByteTrack:** mantém IDs ao longo dos frames para estimar trajetórias e atividades.
- **Regras temporais explicáveis:** classificam atividades e alertas a partir do movimento observado, com limites ajustáveis ao ambiente.
- **Calibração por cena:** estima a direção predominante antes de emitir alertas de contrafluxo e reinicia o histórico ao detectar cortes abruptos.
- **Relatórios determinísticos:** apresentam estatísticas, regras e limitações sem depender de LLM ou chave de API.

## Resultados na Tela e Artefatos Internos

A interface não oferece botões de download. Os resultados ficam nas abas **Vídeo anotado**, **Relatório**, **Dados JSON**, **Linha do tempo de alertas** e **Trajetórias**. A linha do tempo permite abrir o instante do evento no vídeo. As trajetórias são exibidas em tabela paginada de 100 registros, com classes e atividades traduzidas. JSON é uma visão técnica complementar; não é necessário interpretá-lo para explicar os resultados.

A separação dos tempos de pessoas e objetos evita misturar uma cadeira parada com uma pessoa parada. Todos os tipos de atividade, alertas e severidades aparecem, inclusive os que não ocorreram. Cada alerta informa a regra, a severidade e a quantidade de ocorrências. O aquecimento do rastreamento não entra nos tempos classificados. Os arquivos abaixo são mantidos internamente para persistência e consulta, sem exigir downloads.

Os indicadores principais são **Qtd. pessoas**, **Pico de pessoas simultâneas** e **Qtd. alertas**. A quantidade de pessoas continua sendo uma estimativa por rastreamento, sujeita a duplicações após cortes ou oclusões. Os objetos aparecem na análise de atividades e nas trajetórias, sem um indicador genérico de elementos.

Cada análise web é salva em `resultados/<id>/`:

- `anotado.mp4`: caixas, IDs, atividades, trajetórias recentes e contagem de alertas; sem áudio.
- `trajetorias.csv`: frame, timestamp, ID, classe COCO, confiança, caixa, atividade e velocidade.
- `eventos.csv`: tempo, ID, classe, tipo, severidade e velocidade de cada alerta.
- `relatorio.json`: estatísticas, parâmetros, padrões calibrados por cena e eventos.
- `relatorio.md`: resumo legível, insights determinísticos e limitações.
- `estado.json`: conclusão ou erro da tarefa web, recuperável após reiniciar o servidor.

Tempos por atividade somam **segundos por elemento** e podem superar a duração do vídeo. IDs únicos são trilhas e podem contar a mesma pessoa mais de uma vez após oclusões ou cortes. O pico é uma contagem simultânea, não uma estimativa de público real.

## Segurança Implementada e Operação

- Uploads limitados a MP4, AVI, MOV e MKV, com tamanho máximo de 500 MB.
- O vídeo original enviado pela interface é excluído após o processamento.
- Os artefatos gerados permanecem localmente até exclusão manual.
- A aplicação é um MVP local sem autenticação; execute uma única instância do servidor.
- Tarefas interrompidas durante o encerramento do processo precisam ser reenviadas.

## Verificação

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

O modelo é pré-treinado: não se alegam métricas de treinamento próprio nem acurácia sem anotações de referência.

## Entregáveis Acadêmicos

O enunciado exige vídeo de **até 10 minutos**, código publicado e **um PDF com os dois links**; dispensa relatório técnico PDF e slides.

Os documentos estão disponíveis no repositório:

- [PDF de entrega](output/pdf/entrega.pdf): contém os links do repositório e do vídeo de apresentação.
- [Relatório da análise](output/pdf/relatorio_analise.pdf): documento complementar com método, estatísticas, alertas e limitações da execução registrada na análise `261372f51a2d4627a220e106402cf34d`. Novas execuções não atualizam este PDF automaticamente.

## Limitações

Câmera em movimento, cortes suaves, reflexos, monitores exibindo outras pessoas, caixas instáveis, perspectiva e oclusões podem gerar erros. ByteTrack não identifica pessoas reais e não garante continuidade após desaparecimentos longos. A aplicação não detecta caretas, emoções, violência ou interação semântica com objetos. Essas classes não foram escolhidas para este escopo, conforme a liberdade dada no enunciado. Anomalias são sinais definidos pelas regras, sujeitos a revisão humana.

Referências: [Ultralytics tracking](https://docs.ultralytics.com/modes/track/), [YOLOv8](https://docs.ultralytics.com/models/yolov8/), [ByteTrack](https://github.com/ifzhang/ByteTrack), [COCO](https://cocodataset.org/). Consulte a licença AGPL-3.0/Enterprise do Ultralytics antes de redistribuir em outro contexto.

## 🙋‍♂️ Créditos

- **Autor:** José Airton Moreira Filho.
