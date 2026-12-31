"""Execução por CLI, com os mesmos artefatos da interface web."""
import argparse
from pathlib import Path
from uuid import uuid4
from app.comportamento import Configuracao
from app.video import analisar_video, RAIZ

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Rastreamento e análise de circulação em câmera fixa')
    parser.add_argument('video',type=Path)
    parser.add_argument('--saida',type=Path,default=RAIZ/'resultados'/uuid4().hex)
    parser.add_argument('--modelo',type=Path)
    parser.add_argument('--calibracao',type=float,default=5)
    parser.add_argument('--permanencia',type=float,default=10)
    args = parser.parse_args()
    if args.calibracao <= 0 or args.permanencia <= 0:
        parser.error('Os tempos devem ser positivos.')
    resumo = analisar_video(args.video,args.saida,Configuracao(calibracao=args.calibracao,permanencia=args.permanencia),modelo=args.modelo)
    print(f"Concluído: {resumo['frames']} frames; {resumo['pessoas_unicas']} IDs de pessoas; {len(resumo['eventos'])} alertas.")
    print(f'Artefatos: {args.saida.resolve()}')
