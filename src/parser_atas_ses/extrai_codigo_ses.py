"""Extrai, do PDF de cada ata de registro de preços no PNCP, o código SES de cada item.

Nas atas da Secretaria de Saúde do DF, a tabela de itens tem as colunas
ITEM | CÓDIGO SES | CÓDIGO BR | DESCRIÇÃO..., e o código SES aparece logo antes
do código BR (ex.: "28 35934 294881 ILOPROSTA..."). Para cada item da ata (do
arquivo de itens da SEGES), o código BR é procurado no texto do PDF e o número
logo antes dele é o código SES.

A saída é a tabela de itens das atas da SEGES, com todas as colunas originais,
mais as colunas do código SES (NOVAS_COLUNAS) no fim.

Uso:
    python -m parser_atas_ses.extrai_codigo_ses --atas atas.csv --itens atas_itens_2025.csv.zip \
        --catalogo catalogo_sesdf.csv --pdfs pdfs/ --saida codigos_ses.csv [--unidade 926119]
"""
import argparse
import re

from parser_atas_ses import comum

# id_compra_ata: o id_compra da ata, porque o do item vem vazio em parte dos itens.
NOVAS_COLUNAS = ["id_compra_ata", "codigo_ses", "como_encontrado", "candidatos", "confere_catalogo", "arquivos_pdf"]


def candidatos_antes_do_br(texto, br):
    """Números que aparecem logo antes do código BR no texto, na ordem, sem repetir."""
    achados = re.findall(rf"(?<![\w.,/-])(MS\d+|\d{{1,7}})[ \t]+0*{br}(?![\d.,])", texto)
    return list(dict.fromkeys(achados))


def codigo_ses_do_item(texto, numero_item, br, numeros_itens, ses_catalogo):
    """Código SES de um item no texto da ata.

    Returns:
        (codigo_ses, como_encontrado, candidatos). como_encontrado é:
        linha_do_item  - a linha começa com o número do item e o código SES, seguido do BR
                         (ou de "e", "ou", "/" ou de outro BR, quando o item tem mais de
                         um BR e o procurado está numa linha vizinha);
        par_ses_br     - um só número aparece antes do BR no PDF;
        catalogo       - vários números antes do BR; só um deles é SES desse BR no catálogo;
        ambiguo        - vários números antes do BR, sem como escolher;
        nao_encontrado - nenhum número antes do BR (ou o BR não está no PDF).
    """
    if not br:
        return "", "nao_encontrado", []
    if numero_item.strip().isdigit():
        ses = _ses_na_linha_do_item(texto, int(numero_item), br)
        if ses:
            return ses, "linha_do_item", [ses]
    candidatos = candidatos_antes_do_br(texto, br)
    # Um número igual ao de um item da ata é o número do item, não o código SES,
    # a não ser que o catálogo diga que é o SES desse BR.
    validos = [c for c in candidatos
               if esta_no_catalogo(c, ses_catalogo) or not (c.isdigit() and int(c) in numeros_itens)]
    if len(validos) == 1:
        return validos[0], "par_ses_br", candidatos
    if len(validos) > 1:
        no_catalogo = [c for c in validos if esta_no_catalogo(c, ses_catalogo)]
        if len(no_catalogo) == 1:
            return no_catalogo[0], "catalogo", candidatos
        return "", "ambiguo", candidatos
    return "", "nao_encontrado", candidatos


def _ses_na_linha_do_item(texto, n, br):
    """Código SES na linha que começa com o número do item.

    O BR pode vir colado no texto seguinte ("269845100MG/ML"), por isso não há
    limite depois dele. Quando o item tem dois BRs ("333446 e 446467"), a linha do
    item traz o código SES seguido de "e", "ou", "/" ou do outro BR, e o BR
    procurado fica numa das linhas vizinhas.
    """
    linha = re.search(rf"(?m)^[ \t]*0*{n}[ \t]+(MS\d+|\d{{1,7}})[ \t]+0*{br}", texto)
    if linha:
        return linha.group(1)
    linhas = texto.split("\n")
    for i, conteudo in enumerate(linhas):
        m = re.match(rf"[ \t]*0*{n}[ \t]+(MS\d+|\d{{1,7}})[ \t]+(e|ou|/|\d{{5,7}})(?=\s|$)", conteudo)
        if m and any(re.search(rf"(?<![\d.]){br}(?![\d.,])", v) for v in linhas[max(0, i - 3):i + 4]):
            return m.group(1)
    return ""


def esta_no_catalogo(codigo_ses, ses_catalogo):
    """Compara sem os zeros à esquerda: o PDF pode trazer "085293" para o código 85293."""
    return codigo_ses.lstrip("0") in {s.lstrip("0") for s in ses_catalogo}


def confere(codigo_ses, ses_catalogo):
    if not ses_catalogo:
        return "br_fora_do_catalogo"
    if not codigo_ses:
        return ""
    return "sim" if esta_no_catalogo(codigo_ses, ses_catalogo) else "nao"


def extrai(atas, itens, catalogo, pasta_pdfs):
    """As linhas dos itens das atas (todas as colunas da SEGES), com o código SES encontrado no PDF."""
    linhas = []
    for i, ata in enumerate(atas, 1):
        numero = ata["numero_controle_pncp_ata"]
        print(f"{i}/{len(atas)} {numero}", flush=True)
        texto, pdfs = comum.texto_da_ata(ata, pasta_pdfs)
        itens_ata = itens.get(numero, [])
        numeros_itens = {int(it["numero_item"]) for it in itens_ata if it["numero_item"].strip().isdigit()}
        for item in itens_ata:
            br = item["codigo_item"].strip().lstrip("0")
            ses_catalogo = catalogo.get(br, set())
            ses, como, candidatos = codigo_ses_do_item(texto, item["numero_item"], br, numeros_itens, ses_catalogo)
            linhas.append(dict(item, **{
                "id_compra_ata": ata["id_compra"],
                "codigo_ses": ses,
                "como_encontrado": como,
                "candidatos": " ".join(candidatos),
                "confere_catalogo": confere(ses, ses_catalogo),
                "arquivos_pdf": " ".join(p.replace("\\", "/").split("/")[-1] for p in pdfs),
            }))
    return linhas


def resumo(atas, itens, linhas):
    """Totais por item da ata (ata, número do item e BR), sem contar duas vezes os itens com mais de um fornecedor."""
    por_item = {(l["numero_controle_pncp_ata"], l["numero_item"], l["codigo_item"]): l for l in linhas}
    com_ses = [l for l in por_item.values() if l["codigo_ses"]]
    atas_com_ses = {l["numero_controle_pncp_ata"] for l in com_ses}
    contagem = {}
    for l in por_item.values():
        contagem[l["como_encontrado"]] = contagem.get(l["como_encontrado"], 0) + 1
    conferem = sum(1 for l in com_ses if l["confere_catalogo"] == "sim")
    return "\n".join([
        f"Atas: {len(atas)} ({len({a['id_compra'] or a['numero_controle_pncp_ata'] for a in atas})} contratações); "
        f"com itens no arquivo da SEGES: {sum(1 for a in atas if itens.get(a['numero_controle_pncp_ata']))}",
        f"Itens: {len(por_item)} ({len(linhas)} linhas, uma por fornecedor); "
        f"com código SES: {len(com_ses)}, em {len(atas_com_ses)} atas",
        "Como foi encontrado: " + ", ".join(f"{k} {v}" for k, v in sorted(contagem.items())),
        f"Código SES confere com o catálogo da SES: {conferem} de {len(com_ses)}",
    ])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--atas", required=True, help="CSV das atas (formato SEGES, separado por ';')")
    parser.add_argument("--itens", required=True, nargs="+", help="arquivos de itens das atas da SEGES (.csv ou .csv.zip)")
    parser.add_argument("--catalogo", required=True, help="catálogo de bens e insumos da SES-DF (catalogo_sesdf.csv)")
    parser.add_argument("--pdfs", required=True, help="pasta onde os PDFs ficam guardados (são baixados só uma vez)")
    parser.add_argument("--saida", required=True, help="CSV de saída")
    parser.add_argument("--unidade", action="append", help="só as atas desta unidade gerenciadora (pode repetir)")
    args = parser.parse_args(argv)

    atas = comum.le_atas(args.atas, args.unidade)
    itens = comum.le_itens(args.itens, {a["numero_controle_pncp_ata"] for a in atas})
    catalogo = comum.le_catalogo(args.catalogo)
    linhas = extrai(atas, itens, catalogo, args.pdfs)
    colunas = list(dict.fromkeys(c for l in linhas for c in l if c not in NOVAS_COLUNAS)) + NOVAS_COLUNAS
    comum.grava_csv(args.saida, linhas, colunas)
    print()
    print(resumo(atas, itens, linhas))
    print(f"Saída: {args.saida}")


if __name__ == "__main__":
    main()
