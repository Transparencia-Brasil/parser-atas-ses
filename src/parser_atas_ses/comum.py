"""Leitura das entradas (atas, itens, catálogo) e dos PDFs das atas no PNCP."""
import csv
import io
import json
import os
import re
import time
import urllib.request
import zipfile

from pypdf import PdfReader

API_ARQUIVOS = "https://pncp.gov.br/api/pncp/v1/orgaos/{}/compras/{}/{}/atas/{}/arquivos"


def le_csv(caminho):
    """Linhas de um CSV da SEGES (separado por ';'), em .csv ou dentro de um .zip."""
    if caminho.lower().endswith(".zip"):
        with zipfile.ZipFile(caminho) as arquivo:
            membro = next(n for n in arquivo.namelist() if n.lower().endswith(".csv"))
            with io.TextIOWrapper(arquivo.open(membro), encoding="utf-8-sig", newline="") as texto:
                return list(csv.DictReader(texto, delimiter=";"))
    with open(caminho, encoding="utf-8-sig", newline="") as texto:
        return list(csv.DictReader(texto, delimiter=";"))


def le_atas(caminho, unidades=None):
    """Atas do CSV, opcionalmente só as das unidades gerenciadoras pedidas."""
    atas = le_csv(caminho)
    if unidades:
        atas = [a for a in atas if a["codigo_unidade_gerenciadora"] in unidades]
    return atas


def le_itens(caminhos, numeros_atas):
    """Itens das atas pedidas, por número de controle da ata: {ata: [itens]}.

    A ligação é pelo numero_controle_pncp_ata, e não pelo id_compra, que vem
    vazio em parte dos itens. Itens excluídos ficam de fora; o mesmo item
    (ata, item e fornecedor) num arquivo posterior substitui o anterior. Um item
    com mais de um fornecedor fica com uma linha por fornecedor, como na SEGES.
    """
    por_chave = {}
    for caminho in caminhos:
        for linha in le_csv(caminho):
            ata = linha.get("numero_controle_pncp_ata")
            if ata not in numeros_atas:
                continue
            chave = (ata, linha.get("numero_item"), linha.get("ni_fornecedor"))
            if linha.get("item_excluido") == "True":
                por_chave.pop(chave, None)
            else:
                por_chave[chave] = linha
    itens = {}
    for (ata, _, _), linha in sorted(por_chave.items()):
        itens.setdefault(ata, []).append(linha)
    return itens


def le_catalogo(caminho):
    """Catálogo da SES-DF: {código BR: {códigos SES}}. O BR pode vir com sujeira ('448771, 400775')."""
    por_br = {}
    with open(caminho, encoding="utf-8-sig", newline="") as texto:
        for linha in csv.DictReader(texto):
            for br in re.findall(r"\d+", linha["codigo_br"] or ""):
                por_br.setdefault(br.lstrip("0"), set()).add(linha["codigo_ses"].strip())
    return por_br


def _baixa(url):
    for tentativa in range(3):
        try:
            with urllib.request.urlopen(url, timeout=120) as resposta:
                return resposta.read()
        except Exception as erro:
            if tentativa == 2:
                raise RuntimeError(f"não consegui baixar {url}: {erro}")
            time.sleep(5)


def pdfs_da_ata(ata, pasta):
    """Baixa (se ainda não estiverem na pasta) os arquivos da ata no PNCP e devolve os caminhos.

    O link da ata é https://pncp.gov.br/app/atas/{cnpj}/{ano}/{sequencial}/{sequencial_ata}.
    """
    cnpj, ano, sequencial, sequencial_ata = ata["link_ata_pncp"].strip().rstrip("/").split("/")[-4:]
    prefixo = f"{cnpj}_{ano}_{sequencial}_{sequencial_ata}_"
    lista = os.path.join(pasta, prefixo + "arquivos.json")
    if os.path.exists(lista):
        arquivos = json.load(open(lista, encoding="utf-8"))
    else:
        arquivos = json.loads(_baixa(API_ARQUIVOS.format(cnpj, ano, sequencial, sequencial_ata)))
        os.makedirs(pasta, exist_ok=True)
        json.dump(arquivos, open(lista, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    caminhos = []
    for arquivo in arquivos:
        caminho = os.path.join(pasta, f"{prefixo}{arquivo['sequencialDocumento']}.pdf")
        if not os.path.exists(caminho):
            open(caminho, "wb").write(_baixa(arquivo["url"]))
            time.sleep(1)
        caminhos.append(caminho)
    return caminhos


def texto_pdf(caminho):
    """Texto do PDF, preservando a posição das colunas. Fica salvo num .txt ao lado do PDF."""
    txt = caminho[:-4] + ".txt"
    if os.path.exists(txt):
        return open(txt, encoding="utf-8").read()
    texto = "\n".join(pagina.extract_text(extraction_mode="layout") for pagina in PdfReader(caminho).pages)
    open(txt, "w", encoding="utf-8").write(texto)
    return texto


def texto_da_ata(ata, pasta):
    """Texto de todos os arquivos da ata, juntos, e a lista dos PDFs."""
    caminhos = pdfs_da_ata(ata, pasta)
    return "\n".join(texto_pdf(c) for c in caminhos), caminhos


def grava_csv(caminho, linhas, colunas):
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, fieldnames=colunas, delimiter=";")
        escritor.writeheader()
        escritor.writerows(linhas)
