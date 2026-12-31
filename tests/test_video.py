import tempfile
import unittest
from pathlib import Path
import cv2
import numpy as np
from app.video import analisar_video


class VideoTest(unittest.TestCase):
    def test_video_sem_elementos(self):
        with tempfile.TemporaryDirectory() as tmp:
            origem=Path(tmp)/'vazio.mp4'
            saida=Path(tmp)/'saida'
            w=cv2.VideoWriter(str(origem),cv2.VideoWriter_fourcc(*'mp4v'),10,(320,240))
            for _ in range(12):
                w.write(np.zeros((240,320,3),dtype=np.uint8))
            w.release()
            r=analisar_video(origem,saida)
            self.assertEqual(r['frames'],12)
            self.assertEqual(r['elementos_unicos'],0)
            self.assertEqual(r['eventos'],[])
            self.assertEqual(r['codec_saida'],'h264')
            for nome in ['anotado.mp4','relatorio.md','relatorio.json','trajetorias.csv','eventos.csv']:
                self.assertTrue((saida/nome).is_file())
