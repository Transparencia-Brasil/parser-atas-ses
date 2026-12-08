"""Testes da regra que acha o código SES de um item no texto da ata (trechos reais de PDFs)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from parser_atas_ses.extrai_codigo_ses import codigo_ses_do_item  # noqa: E402
from parser_atas_ses.investiga_atas import modelo_cabecalho  # noqa: E402

# Pregão 90081/2025: item, código SES e código BR na mesma linha.
LINHA_DO_ITEM = """
          SES BR
                    ILOPROSTA
28 35934 294881 10 MCG/ML AMPOLA registro              AMP VD 32.994 R$ 28,9400 954.846,3600
29 35934 294881     ML.           AMPOLA registro                         318.282,1200
"""

# Pregão 90072/2025: o número do item fica numa linha e o par SES/BR na seguinte.
PAR_EM_OUTRA_LINHA = """
ITEM     CÓDIGO      DESCRIÇÃO             UNID      MARCA/        APRESENT  QUANT                VALOR
      SES BR                                      FABRICANTE                         UNITÁRIO TOTAL
  16               VIGABATRINA      COMPRIMIDO                        CX C\\  36.715
      7636 272853  COMPRIMIDO                        SABRIL             60           R$ 3,83        R$
  17               500 MG. Ampla    COMPRIMIDO      (SANOFI)                 12.238           140.618,4500
      7636 272853                                                     CX C\\
"""

# Sem código SES: o número antes do BR é o do item.
SEM_SES = """
 9 271392 SORO FISIOLOGICO
10 271392 SORO FISIOLOGICO
"""


class CodigoSesDoItem(unittest.TestCase):
    def test_linha_do_item(self):
        self.assertEqual(codigo_ses_do_item(LINHA_DO_ITEM, "00028", "294881", {28, 29}, {"35934"})[:2],
                         ("35934", "linha_do_item"))

    def test_par_em_outra_linha(self):
        self.assertEqual(codigo_ses_do_item(PAR_EM_OUTRA_LINHA, "00016", "272853", {16, 17}, set())[:2],
                         ("7636", "par_ses_br"))

    def test_numero_do_item_nao_e_codigo_ses(self):
        ses, como, candidatos = codigo_ses_do_item(SEM_SES, "00009", "999999", {9, 10}, set())
        self.assertEqual((ses, como), ("", "nao_encontrado"))
        ses, como, candidatos = codigo_ses_do_item(SEM_SES, "00011", "271392", {9, 10, 11}, set())
        self.assertEqual((ses, como, candidatos), ("", "nao_encontrado", ["9", "10"]))

    def test_catalogo_desempata(self):
        texto = "34675 268478 A\n203455 268478 B\n"
        self.assertEqual(codigo_ses_do_item(texto, "00003", "268478", {3}, {"34675"})[:2], ("34675", "catalogo"))
        self.assertEqual(codigo_ses_do_item(texto, "00003", "268478", {3}, set())[:2], ("", "ambiguo"))

    def test_br_colado_no_texto(self):
        # Pregão da lidocaína: o BR vem colado na concentração.
        texto = "03         90027   269845100MG/ML              FRASCO      registro\n"
        self.assertEqual(codigo_ses_do_item(texto, "00003", "269845", {3}, set())[:2], ("90027", "linha_do_item"))

    def test_item_com_dois_br(self):
        # Palivizumabe: dois BRs ("333446 e 446467"); o código SES fica na linha do item.
        texto = """
                            333446     INJETÁVEL                        SYNAGIS
         15          14244  e          100MG                  FA       (ASTRAZENECA)
                            446467     FRASCO-                         registro
"""
        self.assertEqual(codigo_ses_do_item(texto, "00015", "333446", {15}, set())[:2], ("14244", "linha_do_item"))
        self.assertEqual(codigo_ses_do_item(texto, "00015", "446467", {15}, set())[:2], ("14244", "linha_do_item"))

    def test_item_com_tres_br(self):
        # Carbonato de cálcio + colecalciferol: "396076 / 448608 / ..."; a linha do item traz o SES e outro BR.
        texto = """
                                    396076       500 OU 600 MG DE                       Osteoneo
                                    /            CALCIO)                 +              600MG
               07        21019      448608       COLECALCIFEROL              CP         400UI
"""
        self.assertEqual(codigo_ses_do_item(texto, "00007", "396076", {7}, set())[:2], ("21019", "linha_do_item"))

    def test_zero_a_esquerda_confere_com_catalogo(self):
        from parser_atas_ses.extrai_codigo_ses import confere
        self.assertEqual(confere("085293", {"85293"}), "sim")
        self.assertEqual(confere("5293", {"5292"}), "nao")
        self.assertEqual(confere("5293", set()), "br_fora_do_catalogo")

    def test_sem_codigo_br(self):
        self.assertEqual(codigo_ses_do_item(LINHA_DO_ITEM, "00028", "", {28}, set())[:2], ("", "nao_encontrado"))

    def test_valor_nao_e_codigo(self):
        # "R$ 3,83 272853" não é par: o número antes do BR não pode terminar em vírgula ou ponto.
        self.assertEqual(codigo_ses_do_item("R$ 3,83 272853\n", "00001", "272853", {1}, set())[:2],
                         ("", "nao_encontrado"))


class ModeloCabecalho(unittest.TestCase):
    def test_modelos(self):
        self.assertEqual(modelo_cabecalho(LINHA_DO_ITEM), "ses_br")
        self.assertEqual(modelo_cabecalho("ITEM CATMAT DESCRIÇÃO"), "catmat")
        self.assertEqual(modelo_cabecalho("Item Quantidade Código do item Marca"), "codigo_do_item")
        self.assertEqual(modelo_cabecalho("Item Descrição Marca"), "sem_codigo")


if __name__ == "__main__":
    unittest.main()
