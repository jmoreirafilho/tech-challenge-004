from concurrent.futures import ThreadPoolExecutor
import json
import csv
from itertools import islice
from pathlib import Path
import threading
from uuid import uuid4

from fastapi import FastAPI, File, HTTPException, UploadFile, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.video import RAIZ, analisar_video

aplicacao = FastAPI(title='Observa | Análise de circulação', version='1.0.0')
aplicacao.mount('/static', StaticFiles(directory=RAIZ/'frontend'), name='static')
RESULTADOS = RAIZ/'resultados'
ENTRADAS = RAIZ/'dados'/'videos'
for pasta in (RESULTADOS, ENTRADAS):
    pasta.mkdir(parents=True,exist_ok=True)
executor = ThreadPoolExecutor(max_workers=1)
trava = threading.Lock()
ocupado = False
tarefas = {}
ARQUIVOS = {'anotado.mp4','relatorio.json','relatorio.md','trajetorias.csv','eventos.csv'}


@aplicacao.get('/')
def inicio():
    return FileResponse(RAIZ/'frontend'/'index.html')


def executar(ident, origem):
    global ocupado
    try:
        tarefas[ident].update(estado='processando')
        resumo = analisar_video(origem, RESULTADOS/ident,
                                progresso=lambda p: tarefas[ident].update(progresso=p))
        tarefas[ident].update(estado='concluido', progresso=100, resumo=resumo)
    except Exception as erro:
        tarefas[ident].update(estado='erro', erro=str(erro))
    finally:
        origem.unlink(missing_ok=True)
        (RESULTADOS/ident).mkdir(exist_ok=True)
        (RESULTADOS/ident/'estado.json').write_text(json.dumps(tarefas[ident],ensure_ascii=False),encoding='utf-8')
        with trava:
            ocupado = False


@aplicacao.post('/api/analises', status_code=202)
async def enviar(video: UploadFile = File(...)):
    global ocupado
    extensao = Path(video.filename or '').suffix.lower()
    if extensao not in {'.mp4','.avi','.mov','.mkv'}:
        raise HTTPException(400,'Envie um vídeo MP4, AVI, MOV ou MKV.')
    with trava:
        if ocupado:
            raise HTTPException(409,'Uma análise já está em andamento. Aguarde sua conclusão.')
        ocupado = True
    ident = uuid4().hex
    origem = ENTRADAS/(ident+extensao)
    try:
        tamanho = 0
        with origem.open('wb') as arq:
            while bloco := await video.read(1024*1024):
                tamanho += len(bloco)
                if tamanho > 500*1024*1024:
                    raise HTTPException(413,'O limite de upload é 500 MB.')
                arq.write(bloco)
        if tamanho == 0:
            raise HTTPException(400,'Arquivo vazio.')
        tarefas[ident] = {'id':ident,'estado':'aguardando','progresso':0}
        executor.submit(executar,ident,origem)
        return tarefas[ident]
    except Exception:
        origem.unlink(missing_ok=True)
        with trava:
            ocupado = False
        raise
    finally:
        await video.close()


def validar_id(ident):
    if len(ident) != 32 or any(c not in '0123456789abcdef' for c in ident):
        raise HTTPException(404,'Análise não encontrada.')


@aplicacao.get('/api/analises/{ident}')
def estado(ident: str):
    validar_id(ident)
    if ident in tarefas:
        return tarefas[ident]
    arquivo = RESULTADOS/ident/'estado.json'
    if arquivo.exists():
        return json.loads(arquivo.read_text(encoding='utf-8'))
    raise HTTPException(404,'Análise não encontrada.')


@aplicacao.get('/api/analises/{ident}/trajetorias')
def trajetorias(ident: str, pagina: int = Query(1, ge=1)):
    validar_id(ident)
    caminho = RESULTADOS/ident/'trajetorias.csv'
    if not caminho.is_file():
        raise HTTPException(404, 'Trajetórias não encontradas.')
    limite = 100
    with caminho.open(encoding='utf-8', newline='') as entrada:
        linhas = list(islice(csv.DictReader(entrada), (pagina-1)*limite, pagina*limite+1))
    return {'pagina': pagina, 'linhas': linhas[:limite], 'tem_proxima': len(linhas) > limite}


@aplicacao.get('/api/analises/{ident}/arquivos/{nome}')
def arquivo(ident: str, nome: str):
    validar_id(ident)
    if nome not in ARQUIVOS or not (RESULTADOS/ident/nome).is_file():
        raise HTTPException(404,'Arquivo não encontrado.')
    return FileResponse(RESULTADOS/ident/nome, media_type='video/mp4' if nome.endswith('.mp4') else None)
