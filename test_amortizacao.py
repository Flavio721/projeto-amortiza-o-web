import unittest
from decimal import Decimal as D

import amortizacao as a


class Testes(unittest.TestCase):
    def casos(self):
        for v, t, n in [("10000", "2", "12"), ("1234.56", "1.37", "7"), ("100000", "0.99", "360"),
                        ("0.05", "5", "3"), ("5000", "0", "10"), ("999999.99", "12", "1")]:
            yield a.validar_dados(v, t, n)

    def test_todos_quitam_exatamente(self):
        for v, i, n in self.casos():
            for r in a.calcular_todos(v, i, n):
                self.assertEqual(r.saldo_final, 0, (r.nome, v, i, n))
                self.assertEqual(sum(l.amortizacao for l in r.linhas), v, (r.nome, v, i, n))
                self.assertEqual(r.total_pago, v + r.total_juros, (r.nome, v, i, n))
                self.assertIsNotNone(r.periodo_quitacao)

    def test_sac_exemplo(self):
        r = a.sac(D(1000), D("0.1"), 4)
        self.assertEqual([l.parcela for l in r.linhas[1:]], [D(350), D(325), D(300), D(275)])

    def test_price_exemplo(self):
        r = a.price(D(1000), D("0.1"), 4)
        self.assertEqual(r.linhas[1].parcela, D("315.47"))
        self.assertEqual(r.linhas[1].juros, D("100.00"))

    def test_sam_media(self):
        r = a.sam(D(1000), D("0.1"), 4)
        self.assertAlmostEqual(float(r.linhas[1].parcela), (350 + 315.47) / 2, places=1)

    def test_americano(self):
        r = a.americano(D(1000), D("0.1"), 3)
        self.assertEqual([l.parcela for l in r.linhas[1:]], [D(100), D(100), D(1100)])

    def test_alemao(self):
        r = a.alemao(D(1000), D("0.1"), 4)
        self.assertEqual(r.linhas[0].parcela, D("90.91"))  # juros antecipados
        self.assertEqual(len({l.parcela for l in r.linhas[1:-1]}), 1)

    def test_variaveis(self):
        r = a.pagamentos_variaveis(D(1000), D("0.1"), 4, ["500", "500", "0", "0"])
        self.assertEqual(r.periodo_quitacao, 2)
        r = a.pagamentos_variaveis(D(1000), D("0.1"), 3, ["100", "100", "100"])
        self.assertIsNone(r.periodo_quitacao)
        self.assertEqual(r.saldo_final, D(700))

    def test_validacoes(self):
        for args in [("-1", "2", "12"), ("1000", "-2", "12"), ("1000", "2", "-3"), ("1000", "2", "0"),
                     ("1000", "2", "12.5"), ("0", "2", "12"), ("abc", "2", "12"), ("", "2", "12")]:
            with self.assertRaises(a.ErroDeEntrada, msg=args):
                a.validar_dados(*args)
        with self.assertRaises(a.ErroDeEntrada):
            a.pagamentos_variaveis(D(1000), D("0.1"), 2, ["800", "300"])
        with self.assertRaises(a.ErroDeEntrada):
            a.pagamentos_variaveis(D(1000), D("0.1"), 2, ["-1", "300"])


if __name__ == "__main__":
    unittest.main()
