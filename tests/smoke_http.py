"""Smoke opcional contra servidor em execução: python tests/smoke_http.py."""
from pathlib import Path
import tempfile
import time
import cv2
import httpx
import numpy as np

with tempfile.TemporaryDirectory() as tmp:
    p=Path(tmp)/'smoke.mp4'
    writer=cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*'mp4v'),10,(320,240))
    for _ in range(12):
        writer.write(np.zeros((240,320,3),dtype=np.uint8))
    writer.release()
    with httpx.Client(base_url='http://localhost:8000',timeout=30) as client:
        with p.open('rb') as video:
            response=client.post('/api/analises',files={'video':('smoke.mp4',video,'video/mp4')})
        assert response.status_code==202,response.text
        ident=response.json()['id']
        for _ in range(60):
            tarefa=client.get('/api/analises/'+ident).json()
            if tarefa['estado'] in {'concluido','erro'}:
                break
            time.sleep(.5)
        assert tarefa['estado']=='concluido',tarefa
        for nome in ['anotado.mp4','relatorio.json','relatorio.md','eventos.csv','trajetorias.csv']:
            assert client.get(f'/api/analises/{ident}/arquivos/{nome}').status_code==200,nome
        print('Upload 202, processamento concluído e cinco downloads HTTP 200; ID:',ident)
