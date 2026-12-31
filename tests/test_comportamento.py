import unittest
from app.comportamento import Analisador, Configuracao


def simular(motor, ident, vx, inicio=0, duracao=4, x=0, classe='person'):
    for i in range(int(duracao*10)+1):
        t = inicio+i/10
        px = x+vx*i/10*100
        motor.observar(ident,classe,[px,0,px+50,100],t)


class ComportamentoTest(unittest.TestCase):
    def test_atividades_e_tempos(self):
        motor=Analisador()
        simular(motor,1,0)
        simular(motor,2,.5)
        simular(motor,3,2)
        self.assertEqual(motor.trilhas[1].atividades.most_common(1)[0][0],'parado')
        self.assertEqual(motor.trilhas[2].atividades.most_common(1)[0][0],'andando')
        self.assertEqual(motor.trilhas[3].atividades.most_common(1)[0][0],'correndo')
        self.assertAlmostEqual(motor.trilhas[2].observado,3.6)

    def test_severidade_e_supressao(self):
        motor=Analisador(Configuracao(permanencia=1))
        simular(motor,1,0)
        simular(motor,2,4)
        self.assertEqual(sum(e['tipo']=='movimento_brusco' for e in motor.eventos),1)
        self.assertIn('baixa',{e['severidade'] for e in motor.eventos})
        self.assertIn('alta',{e['severidade'] for e in motor.eventos})

    def test_contrafluxo_so_apos_calibracao(self):
        motor=Analisador(Configuracao(calibracao=3))
        simular(motor,1,.5,duracao=3)
        simular(motor,2,-.5,inicio=4)
        self.assertTrue(motor.baseline['direcao_confiavel'])
        self.assertTrue(any(e['tipo']=='contrafluxo' for e in motor.eventos))
        self.assertTrue(all(e['tempo_s']>3 for e in motor.eventos if e['tipo']=='contrafluxo'))

    def test_sem_baseline_e_sem_deteccao(self):
        motor=Analisador()
        self.assertIsNone(motor.resumo()['padrao_fluxo'])
        self.assertEqual(motor.resumo()['elementos_unicos'],0)
        r=motor.resumo()
        self.assertEqual(r['atividades_pessoas_segundos'],{'parado':0,'andando':0,'correndo':0})
        self.assertEqual(r['atividades_objetos_segundos'],{'parado':0,'em_movimento':0})
        self.assertEqual(len(r['catalogo_alertas']),4)
        self.assertTrue(all(a['quantidade']==0 and a['regra'] for a in r['catalogo_alertas']))
        self.assertEqual(r['severidades'],{'baixa':0,'media':0,'alta':0})

    def test_objeto_nao_corre(self):
        motor=Analisador()
        simular(motor,1,2,classe='backpack')
        self.assertNotIn('correndo',motor.trilhas[1].atividades)
        self.assertIn('em_movimento',motor.trilhas[1].atividades)
        resumo=motor.resumo()
        self.assertGreater(resumo['atividades_objetos_segundos']['em_movimento'],0)
        self.assertEqual(sum(resumo['atividades_pessoas_segundos'].values()),0)

    def test_oclusao_nao_conta_tempo_ausente(self):
        motor=Analisador()
        simular(motor,1,0,duracao=1)
        antes=motor.trilhas[1].observado
        motor.observar(1,'person',[500,0,550,100],10)
        self.assertEqual(motor.trilhas[1].observado,antes)
        self.assertFalse(motor.eventos)

    def test_retomada_requer_nova_janela(self):
        motor=Analisador()
        simular(motor,1,0,duracao=1)
        motor.observar(1,'person',[500,0,550,100],2.1)
        atividade,_=motor.observar(1,'person',[500,0,550,100],2.2)
        self.assertEqual(atividade,'aquecendo')
        self.assertFalse(motor.eventos)

    def test_cena_reinicia_calibracao(self):
        motor=Analisador(Configuracao(calibracao=2))
        simular(motor,1,.5,duracao=3)
        motor.nova_cena(10)
        simular(motor,100001,-.5,inicio=10,duracao=3)
        self.assertEqual(len(motor.padroes_cenas),1)
        self.assertLess(motor.baseline['direcao'][0],0)
        self.assertFalse(any(e['tipo']=='contrafluxo' for e in motor.eventos))


if __name__=='__main__':
    unittest.main()
