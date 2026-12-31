import unittest
import tempfile
import csv
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.api import aplicacao


class APITest(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(aplicacao)

    def test_pagina_e_validacao(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(self.client.post('/api/analises',files={'video':('x.txt',b'abc')}).status_code,400)
        self.assertEqual(self.client.post('/api/analises',files={'video':('x.mp4',b'')}).status_code,400)

    def test_id_e_arquivo_invalidos(self):
        self.assertEqual(self.client.get('/api/analises/invalido').status_code,404)
        self.assertEqual(self.client.get('/api/analises/'+'a'*32+'/arquivos/estado.json').status_code,404)
        self.assertEqual(self.client.get('/api/analises/referencia_fiap').status_code,404)
        self.assertEqual(self.client.get('/api/analises/referencia_fiap/arquivos/anotado.mp4').status_code,404)

    def test_trajetorias_paginadas(self):
        with tempfile.TemporaryDirectory() as tmp:
            ident='a'*32
            pasta=Path(tmp)/ident
            pasta.mkdir()
            with (pasta/'trajetorias.csv').open('w',newline='',encoding='utf-8') as arq:
                writer=csv.DictWriter(arq,fieldnames=['frame','classe'])
                writer.writeheader()
                writer.writerows({'frame':i,'classe':'person'} for i in range(102))
            with patch('app.api.RESULTADOS',Path(tmp)):
                primeira=self.client.get(f'/api/analises/{ident}/trajetorias').json()
                segunda=self.client.get(f'/api/analises/{ident}/trajetorias?pagina=2').json()
                self.assertEqual(len(primeira['linhas']),100)
                self.assertTrue(primeira['tem_proxima'])
                self.assertEqual([l['frame'] for l in segunda['linhas']],['100','101'])
                self.assertFalse(segunda['tem_proxima'])
                self.assertEqual(self.client.get(f'/api/analises/{ident}/trajetorias?pagina=0').status_code,422)

    def test_ocupado(self):
        with patch('app.api.ocupado',True):
            self.assertEqual(self.client.post('/api/analises',files={'video':('x.mp4',b'abc')}).status_code,409)
