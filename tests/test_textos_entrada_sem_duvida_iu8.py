"""IU.8 (29/11/2026): avisos e pendências das janelas de entrada sem o código da dúvida («(D-450)»).

As mensagens da validação do domínio citam a dúvida que registra a decisão; na janela de entrada só sai o texto
(`estructo_ui.textos_tela.sem_codigos`). Oráculo: as frases esperadas foram escritas à mão a partir das mensagens
reais do domínio (aterro do muro, critérios, sapatas)."""
import ast
import re
from pathlib import Path

import pytest

from estructo_ui.textos_tela import sem_codigos

RAIZ_DOMINIO = Path(__file__).resolve().parents[1] / "estructo"
CODIGO = re.compile(r"\bD-\d")


@pytest.mark.parametrize("texto, esperado", [
    ("M1: sobrecarga no aterro q = 1,02 tf/m² (10 kPa), abaixo do mínimo de 2,04 tf/m² (20 kPa) dos critérios "
     "(D-450).", "M1: sobrecarga no aterro q = 1,02 tf/m² (10 kPa), abaixo do mínimo de 2,04 tf/m² (20 kPa) dos "
                 "critérios."),
    ("Prática usual para aterro com tráfego; D-450", "Prática usual para aterro com tráfego"),
    ("NBR 6122:2022 (σmáx <= σadm sem FS adicional — D-06; D-32)", "NBR 6122:2022 (σmáx <= σadm sem FS adicional)"),
    ("coeficiente × γn = 1,4 (13.2.3, D-300)", "coeficiente × γn = 1,4 (13.2.3)"),
    ("Decisão do engenheiro (D-148): espaçamento mínimo 2,5·Ø", "Decisão do engenheiro: espaçamento mínimo 2,5·Ø"),
    ("Hipótese da D-383, aguardando o Eng. Rodrigo", "Hipótese, aguardando o Eng. Rodrigo"),
    ("2·s, primárias fora da resistência — D-70", "2·s, primárias fora da resistência"),
    ("dimensionamento do pilar (D-204, Q.5d3) ok", "dimensionamento do pilar ok"),
    ("x (D-34 item 10) y", "x y"),
    ("sem código nenhum (NBR 6118, 7.4)", "sem código nenhum (NBR 6118, 7.4)"),
])
def test_tira_o_codigo_e_arruma_a_pontuacao(texto, esperado):
    assert sem_codigos(texto) == esperado


def test_nenhuma_mensagem_do_dominio_fica_com_codigo_ou_parentese_vazio():
    """Todo texto do domínio que cita uma dúvida sai limpo: sem D-xxx, sem «()», sem vírgula solta antes do «)»."""
    achados = []
    for arquivo in sorted(RAIZ_DOMINIO.rglob("*.py")):
        arvore = ast.parse(arquivo.read_text(encoding="utf-8"))
        docs = {id(no.body[0].value) for no in ast.walk(arvore)                     # docstrings não vão à tela
                if isinstance(no, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and no.body
                and isinstance(no.body[0], ast.Expr) and isinstance(no.body[0].value, ast.Constant)}
        for no in ast.walk(arvore):
            if (isinstance(no, ast.Constant) and isinstance(no.value, str) and id(no) not in docs
                    and CODIGO.search(no.value)):
                limpo = sem_codigos(no.value)
                if CODIGO.search(limpo) or re.search(r"\(\s*\)|[,;]\s*\)|\(\s*[,;]", limpo):
                    achados.append(f"{arquivo.relative_to(RAIZ_DOMINIO)}:{no.lineno}: {limpo[:90]!r}")
    assert not achados, "\n".join(achados)


def test_dados_do_edificio_mostram_o_aviso_do_aterro_sem_o_codigo(qtbot):
    from estructo_ui.janelas.edificio import JanelaEdificio
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    muro = next(m for p in e.pavimentos for m in p.muros)
    muro.sobrecarga = 10.0                                    # kPa, abaixo dos 20 kPa do critério
    j = JanelaEdificio(e, projeto=projeto)
    qtbot.addWidget(j)
    qtbot.waitUntil(lambda: bool(j.pendencias.text()))       # JA.8d: conferidas logo depois de a janela abrir
    texto = j.pendencias.text()
    assert "sobrecarga no aterro" in texto and "abaixo do mínimo" in texto
    assert not CODIGO.search(texto)
