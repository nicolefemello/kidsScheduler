from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from kidsScheduler.modules.exporter import exportar_csv
from kidsScheduler.modules.loader import (
    carregar_historico,
    carregar_voluntarios,
    ids_bloqueados_no_primeiro_domingo,
)
from kidsScheduler.modules.scheduler import domingos_do_mes, gerar_escala_mes
from kidsScheduler.modules.validator import validar_escala

BASE = Path(__file__).resolve().parents[1]


class TestGeradorEscala(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.voluntarios = carregar_voluntarios(BASE / "voluntarios.json")

    def gerar(self, ano: int, mes: int, seed: int = 42):
        domingos = domingos_do_mes(ano, mes)
        cultos = {posicao: (2 if posicao % 2 else 1) for posicao, _ in domingos}
        escala = gerar_escala_mes(
            ano=ano,
            mes=mes,
            domingos=domingos,
            cultos_por_domingo=cultos,
            voluntarios=self.voluntarios,
            indisponibilidades={posicao: set() for posicao, _ in domingos},
            ids_bloqueados_primeiro_domingo=set(),
            seed=seed,
        )
        erros = validar_escala(escala, {}, set())
        self.assertEqual(erros, [])
        return escala

    def test_cadastro_atual_e_carregado(self):
        self.assertEqual(len(self.voluntarios), 57)
        elegiveis = [v for v in self.voluntarios if v.ativo and not v.is_lider]
        self.assertEqual(len(elegiveis), 48)

    def test_mes_com_quatro_domingos(self):
        escala = self.gerar(2026, 12)
        self.assertEqual(len(escala.domingos), 4)
        ids = [v.id for dom in escala.domingos for v in dom.equipe_salinhas()]
        self.assertEqual(len(ids), len(set(ids)))
        for dom in escala.domingos:
            self.assertGreaterEqual(len(dom.green.todos()), 6 if dom.numero_domingo == 2 else 5)
            self.assertEqual(len(dom.green.brinquedao), 2)
            self.assertEqual(len(dom.plaquinha), 2)
            self.assertTrue(dom.recepcao.funcoes.recepcao)

    def test_mes_com_cinco_domingos(self):
        escala = self.gerar(2027, 1, seed=12)
        self.assertEqual(len(escala.domingos), 5)
        self.assertTrue(all(dom.cultos >= 1 for dom in escala.domingos))

    def test_lideres_nunca_entram_na_equipe(self):
        escala = self.gerar(2026, 12)
        equipe = [v for dom in escala.domingos for v in dom.equipe_salinhas()]
        self.assertFalse(any(v.is_lider for v in equipe))

    def test_csv_alimenta_o_historico_do_mes_seguinte(self):
        domingos = domingos_do_mes(2026, 12)
        escala = gerar_escala_mes(
            ano=2026,
            mes=12,
            domingos=domingos,
            cultos_por_domingo={pos: 1 for pos, _ in domingos},
            voluntarios=self.voluntarios,
            indisponibilidades={},
            ids_bloqueados_primeiro_domingo=set(),
            seed=55,
        )
        with TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "escala_2026_12.csv"
            exportar_csv(escala, caminho)
            historico = carregar_historico(pasta)
            bloqueados = ids_bloqueados_no_primeiro_domingo(historico, 2027, 1)
            ids_primeiro = {
                v.id for v in escala.domingos[0].equipe_salinhas()
            }
            ids_ultimo = {
                v.id for v in escala.domingos[-1].equipe_salinhas()
            }
            self.assertTrue(ids_primeiro.issubset(bloqueados))
            self.assertTrue(ids_ultimo.issubset(bloqueados))

    def test_bloqueio_no_primeiro_domingo(self):
        domingos = domingos_do_mes(2026, 12)
        bloqueado = {4}
        escala = gerar_escala_mes(
            ano=2026,
            mes=12,
            domingos=domingos,
            cultos_por_domingo={pos: 1 for pos, _ in domingos},
            voluntarios=self.voluntarios,
            indisponibilidades={},
            ids_bloqueados_primeiro_domingo=bloqueado,
            seed=91,
        )
        primeira_equipe = escala.domingos[0].equipe_salinhas()
        self.assertNotIn(4, {v.id for v in primeira_equipe})
        self.assertEqual(validar_escala(escala, {}, bloqueado), [])


if __name__ == "__main__":
    unittest.main()
