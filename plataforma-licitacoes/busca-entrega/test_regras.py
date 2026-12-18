"""Exemplos que documentam as regras. Rode: python3 -m pytest test_regras.py  (ou python3 test_regras.py)"""
import regras as R
import busca_entrega as B


def g(obj):
    return R.grupo(R.norm(obj))


def estrela(obj, itens=()):
    x = {"id": "teste", "obj": obj, "it": [list(i) for i in itens]}
    return B.classificar(x, {})


def test_grupos():
    assert g("Prestação de serviços de digitalização e indexação de documentos") == "D"
    assert g("Serviços de arquivologia com mão de obra dedicada") == "D"           # "mão de obra" não é obra
    assert g("Fábrica de software medida em pontos de função") == "M"
    assert g("Desenvolvimento de software por UST") == "M"
    assert g("Locação de sistema integrado de gestão pública (ERP)") == "L"          # licença/locação: nunca ⭐
    assert g("Aquisição de notebooks e monitores") == "Q"                             # produto
    assert g("Contratação de link de internet dedicado") == "F"
    assert g("Outsourcing de impressão com locação de multifuncionais") == "P"
    assert g("Hospedagem em nuvem do sistema e-SUS APS") == "T"                      # e-SUS é software
    assert g("Pavimentação asfáltica e obras de drenagem") is None                    # fora do ramo
    assert g("Digitalização e microfilmagem de prontuários") == "D"                  # palavra forte vence
    assert g("Elaboração e implementação da BNCC Computação") == "E"
    # "portaria" de serviço de portaria sai; citação de portaria do governo não tira a licitação
    assert g("Serviços de portaria e recepção") is None
    assert g("Desenvolvimento e manutenção de software, conforme a Portaria SGD/MGI nº 750, de 2023") == "M"
    assert g("Desenvolvimento, manutenção, sustentação, testes e controle de qualidade de software por perfil profissional alocado") == "M"
    # manutenção do ERP já implantado é serviço de software; com locação/licença continua "L"
    assert g("Manutenção corretiva, adaptativa, perfectiva e evolutiva, suporte técnico e sustentação dos módulos do ERP público municipal já implantado") == "M"
    assert g("Locação de ERP com manutenção corretiva e evolutiva") == "L"


def test_estrela_e_fixo_mensal():
    x = estrela("Serviços de hospedagem de e-mail em nuvem",
                [(24, "Mês", "Hospedagem de e-mail", 954.0, 22896.0, "S", False)])
    assert x["sel"] and x["fm"] == "24 meses × R$ 954,00"
    # item marcado "M" no PNCP, mas a descrição é serviço: continua ⭐
    x = estrela("Serviços de TI", [(12, "Mês", "Suporte técnico em informática", 1000.0, 12000.0, "M", False)])
    assert x["sel"] and not x["prod"]
    # produto de verdade: sai do ⭐
    x = estrela("Serviços de digitalização com fornecimento de scanners",
                [(10, "Unidade", "Scanner de produção A3", 50000.0, 500000.0, "M", False),
                 (1, "Serviço", "Digitalização", 10000.0, 10000.0, "S", False)])
    assert x["g"] == "D" and x["prod"] and not x["sel"]


def test_revisao_manual():
    x = B.classificar({"id": "123", "obj": "Locação de sistema", "it": []}, {"incluir": {"123": "conferido"}})
    assert x["sel"] and x["nota"] == "conferido"


def test_extensao_dos_documentos():
    import io, zipfile
    assert B.extensao(b"%PDF-1.7 ...", "2_edital") == ".pdf"                         # título sem extensão
    z = io.BytesIO(); zipfile.ZipFile(z, "w").writestr("edital.pdf", b"%PDF")
    assert B.extensao(z.getvalue(), "Edital e anexos") == ".zip"
    o = io.BytesIO(); zf = zipfile.ZipFile(o, "w"); zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet"); zf.close()
    assert B.extensao(o.getvalue(), "anexo 1") == ".ods"
    nome = B.nome_arquivo("2", "Anexo V - Planilha de composição de custos e formação de preços do ponto de função (editável)", ".zip")
    assert nome.endswith(".zip") and len(nome) <= 90                               # corta o título, não a extensão
    assert B.nome_arquivo("1", "Edital.pdf", ".pdf") == "1_edital.pdf"


if __name__ == "__main__":
    test_grupos(); test_estrela_e_fixo_mensal(); test_revisao_manual(); test_extensao_dos_documentos(); print("ok")
