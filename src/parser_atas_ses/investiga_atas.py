"""Investiga se as atas no PNCP seguem o mesmo modelo e trazem o código SES e o código BR de cada item.

Para cada ata, olha o cabeçalho da tabela de itens no PDF e, para cada item da
ata (do arquivo de itens da SEGES), se o código BR aparece no PDF, se há um
código SES junto dele e se esse par confere com o catálogo da SES-DF.

Modelos de cabeçalho encontrados:
    ses_br          - ITEM | CÓDIGO SES | CÓDIGO BR (Secretaria de Saúde)
    catmat          - ITEM | CATMAT (só o código BR)
    codigo_do_item  - "Código do item" com a classificação da despesa, sem SES nem BR
    sem_codigo      - nenhum dos anteriores

Uso:
    python -m parser_atas_ses.investiga_atas --atas atas.csv --itens atas_itens_2025.csv.zip \
        --catalogo catalogo_sesdf.csv --pdfs pdfs/ --saida investigacao.csv
"""
import argparse
import re

from parser_atas_ses import comum
from parser_atas_ses.extrai_codigo_ses import codigo_ses_do_item, esta_no_catalogo

COLUNAS = ["numero_controle_pncp_ata", "id_compra", "numero_ata_registro_preco", "codigo_unidade_gerenciadora",
           "nome_unidade_gerenciadora", "arquivos_pdf", "modelo_cabecalho", "itens_seges", "itens_com_br_no_pdf",
           "itens_com_codigo_ses", "itens_ses_confere_catalogo"]


def modelo_cabecalho(texto):
    if re.search(r"SES\s+BR", texto):
        return "ses_br"
    if re.search(r"CATMAT", texto, re.I):
        return "catmat"
    if re.search(r"C[óo]digo do item", texto, re.I):
        return "codigo_do_item"
    return "sem_codigo"


def investiga(atas, itens, catalogo, pasta_pdfs):
    linhas = []
    for i, ata in enumerate(atas, 1):
        numero = ata["numero_controle_pncp_ata"]
        print(f"{i}/{len(atas)} {numero}", flush=True)
        texto, pdfs = comum.texto_da_ata(ata, pasta_pdfs)
        # Um item com mais de um fornecedor conta uma vez só.
        itens_ata = list({(it["numero_item"], it["codigo_item"]): it for it in itens.get(numero, [])}.values())
        numeros_itens = {int(it["numero_item"]) for it in itens_ata if it["numero_item"].strip().isdigit()}
        com_br = com_ses = confere = 0
        for item in itens_ata:
            br = item["codigo_item"].strip().lstrip("0")
            if br and re.search(rf"(?<![\d.]){br}(?![\d.,])", texto):
                com_br += 1
            ses_catalogo = catalogo.get(br, set())
            ses, _, _ = codigo_ses_do_item(texto, item["numero_item"], br, numeros_itens, ses_catalogo)
            com_ses += bool(ses)
            confere += bool(ses) and esta_no_catalogo(ses, ses_catalogo)
        linhas.append({
            "numero_controle_pncp_ata": numero,
            "id_compra": ata["id_compra"],
            "numero_ata_registro_preco": ata["numero_ata_registro_preco"],
            "codigo_unidade_gerenciadora": ata["codigo_unidade_gerenciadora"],
            "nome_unidade_gerenciadora": ata["nome_unidade_gerenciadora"],
            "arquivos_pdf": len(pdfs),
            "modelo_cabecalho": modelo_cabecalho(texto),
            "itens_seges": len(itens_ata),
            "itens_com_br_no_pdf": com_br,
            "itens_com_codigo_ses": com_ses,
            "itens_ses_confere_catalogo": confere,
        })
    return linhas


def resumo(linhas):
    """Totais por unidade gerenciadora."""
    por_unidade = {}
    for l in linhas:
        u = por_unidade.setdefault((l["codigo_unidade_gerenciadora"], l["nome_unidade_gerenciadora"]),
                                   {"atas": 0, "contratacoes": set(), "modelos": {}, "itens": 0, "br": 0, "ses": 0, "confere": 0})
        u["atas"] += 1
        u["contratacoes"].add(l["id_compra"])
        u["modelos"][l["modelo_cabecalho"]] = u["modelos"].get(l["modelo_cabecalho"], 0) + 1
        u["itens"] += l["itens_seges"]
        u["br"] += l["itens_com_br_no_pdf"]
        u["ses"] += l["itens_com_codigo_ses"]
        u["confere"] += l["itens_ses_confere_catalogo"]
    saida = []
    for (codigo, nome), u in sorted(por_unidade.items(), key=lambda x: -x[1]["atas"]):
        modelos = ", ".join(f"{k} {v}" for k, v in sorted(u["modelos"].items()))
        saida.append(f"{codigo} {nome}: {u['atas']} atas, {len(u['contratacoes'])} contratações; modelo: {modelos}; "
                     f"itens {u['itens']}, com BR no PDF {u['br']}, com código SES {u['ses']}, "
                     f"SES confere com o catálogo {u['confere']}")
    return "\n".join(saida)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--atas", required=True, help="CSV das atas (formato SEGES, separado por ';')")
    parser.add_argument("--itens", required=True, nargs="+", help="arquivos de itens das atas da SEGES (.csv ou .csv.zip)")
    parser.add_argument("--catalogo", required=True, help="catálogo de bens e insumos da SES-DF (catalogo_sesdf.csv)")
    parser.add_argument("--pdfs", required=True, help="pasta onde os PDFs ficam guardados (são baixados só uma vez)")
    parser.add_argument("--saida", required=True, help="CSV de saída, uma linha por ata")
    parser.add_argument("--unidade", action="append", help="só as atas desta unidade gerenciadora (pode repetir)")
    args = parser.parse_args(argv)

    atas = comum.le_atas(args.atas, args.unidade)
    itens = comum.le_itens(args.itens, {a["numero_controle_pncp_ata"] for a in atas})
    catalogo = comum.le_catalogo(args.catalogo)
    linhas = investiga(atas, itens, catalogo, args.pdfs)
    comum.grava_csv(args.saida, linhas, COLUNAS)
    print()
    print(resumo(linhas))
    print(f"Saída: {args.saida}")


if __name__ == "__main__":
    main()
