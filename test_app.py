"""Testes: python -m unittest"""
import io
import os
import tempfile
import unittest

import banco
from app import app
from otimizacao import custo, resolver


class TesteModelo(unittest.TestCase):
    def test_igual_a_forca_bruta(self):
        for d, s, h, cap in [(590.4, 8, 2, None), (590.4, 8, 2, 40), (1000, 50, 4, None), (2, 0.1, 50, None)]:
            maximo = cap or 3000
            melhor = min(range(1, maximo + 1), key=lambda q: custo(q, d, s, h))
            self.assertEqual(resolver(d, s, h, cap)["q_otimo"], melhor)


class TesteApi(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        app.config["BANCO"] = os.path.join(self.pasta.name, "teste.db")
        banco.criar_tabela(app.config["BANCO"])
        self.cliente = app.test_client()

    def tearDown(self):
        self.pasta.cleanup()

    def test_calcula_salva_e_exporta(self):
        dados = {"produto": "Café", "demanda_anual": "590,4", "custo_pedido": 8, "custo_estoque": 2}
        self.assertEqual(self.cliente.post("/api/calcular", json=dados).get_json()["q_otimo"], 69)
        csv_exportado = self.cliente.get("/api/exportar").data
        resposta = self.cliente.post("/api/importar", data={"arquivo": (io.BytesIO(csv_exportado), "a.csv")})
        self.assertEqual(resposta.get_json()["importados"], 1)
        self.assertEqual(len(self.cliente.get("/api/historico").get_json()), 2)

    def test_mercadinho_nao_salva_no_historico(self):
        produtos = self.cliente.get("/api/mercadinho").get_json()
        self.assertEqual(len(produtos), 10)
        self.assertEqual(self.cliente.post("/api/simular", json=produtos[0]["dados"]).status_code, 200)
        self.assertEqual(self.cliente.get("/api/historico").get_json(), [])

    def test_recusa_dados_invalidos(self):
        for valor in ["", "abc", -1, 0, "nan", "inf"]:
            dados = {"produto": "x", "demanda_anual": valor, "custo_pedido": 8, "custo_estoque": 2}
            self.assertEqual(self.cliente.post("/api/calcular", json=dados).status_code, 400)


if __name__ == "__main__":
    unittest.main()
