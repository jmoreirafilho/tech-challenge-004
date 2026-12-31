"""Baixa a referência do enunciado; falha explicitamente se o Drive bloquear."""
from pathlib import Path
import gdown

if __name__ == '__main__':
    destino = Path(__file__).resolve().parent/'dados'/'videos'/'referencia_fiap.mp4'
    destino.parent.mkdir(parents=True,exist_ok=True)
    gdown.download(id='1L4pZEPDW3P4GZfYZwyszgoDIpLiiEMfU',output=str(destino),quiet=False)
