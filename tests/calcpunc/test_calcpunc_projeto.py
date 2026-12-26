"""Pilar no formato do arquivo (projeto.py): exemplo, normalização, altura útil, unidades, ρ,
protensão, seção circular e arquivo de projeto (ida e volta pelo JSON)."""

import copy
import json
import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import parametros as pm
from estructo.puncao.calcpunc import projeto as pj

NBR = pm.CRITERIOS_NBR


def pilar(**mudancas_laje) -> dict:
    p = copy.deepcopy(pj.PILAR_EXEMPLO)
    p["laje"].update(mudancas_laje)
    return p


def calcular(p: dict, crit: pm.Criterios = NBR) -> calc.Resultado:
    res, erro = pj.calcular_pilar(p, crit)
    assert erro is None, erro
    return res


# ---------------------------------------------------------------- exemplo do ESPEC


@pytest.mark.parametrize("posicao, tau_c, tau_c1, n, linhas, ok", [
    ("interno", 1.13, 0.83, 8, 3, True),
    ("borda_superior", 2.24, 1.63, 11, 5, True),
    ("borda_esquerda", 1.87, 1.19, 7, 3, True),
    ("canto_sup_esq", 3.59, 2.23, 8, 6, False)])
def test_exemplo_reproduz_os_valores_de_referencia(posicao, tau_c, tau_c1, n, linhas, ok):
    p = pilar()
    p["posicao"] = posicao
    res = calcular(p)
    assert round(res.c.tau_sd, 2) == tau_c
    assert round(res.c1.tau_sd, 2) == tau_c1
    assert round(res.tau_rd1, 2) == 0.54
    assert round(res.tau_rd2, 2) == 5.09
    assert res.precisa_armadura and res.armadura.ok
    assert (res.armadura.n, res.armadura.n_linhas) == (n, linhas)
    assert res.ok is ok
    if not ok:      # canto: reprova só no colapso progressivo (19.5.4)
        assert round(res.colapso.as_det, 2) == 3.14
        assert round(res.colapso.as_nec, 2) == 3.31
        assert not res.colapso.ok
        assert len(res.erros) == 1 and "Colapso progressivo" in res.erros[0]


def test_exemplo_nao_muda_e_novo_pilar_copia():
    original = copy.deepcopy(pj.PILAR_EXEMPLO)
    p = pj.novo_pilar("P5")
    p["laje"]["h"] = 99.0
    p["carregamentos"].append(["C2", 1.0, 0.0, 0.0])
    assert pj.PILAR_EXEMPLO == original
    assert p["nome"] == "P5"
    base = pilar(fck=40.0)
    base["furos"] = [[20.0, 10.0, 60.0, 0.0]]
    dup = pj.novo_pilar("P6", base)
    assert dup["nome"] == "P6" and dup["laje"]["fck"] == 40.0 and dup["furos"] == base["furos"]
    dup["furos"][0][0] = 1.0
    assert base["furos"][0][0] == 20.0


# ---------------------------------------------------------------- normalização


def test_normalizar_completa_os_campos_ausentes():
    assert pj.normalizar_pilar({}) == pj.PILAR_EXEMPLO
    assert pj.normalizar_pilar(None) == pj.PILAR_EXEMPLO
    p = pj.normalizar_pilar({"nome": "P9", "b": 30, "laje": {"h": 20}, "puncao": {"phi": 10}})
    assert p["nome"] == "P9" and p["b"] == 30.0 and isinstance(p["b"], float)
    assert p["laje"]["h"] == 20.0 and p["puncao"]["phi"] == 10.0
    for k, v in pj.PILAR_EXEMPLO["laje"].items():
        if k != "h":
            assert p["laje"][k] == v, k
    assert set(p) == set(pj.PILAR_EXEMPLO) and set(p["laje"]) == set(pj.PILAR_EXEMPLO["laje"])
    assert p["carregamentos"] == pj.PILAR_EXEMPLO["carregamentos"]
    assert p["puncao"]["tipo"] == pm.ESTRIBO
    # nome em branco volta ao padrão
    assert pj.normalizar_pilar({"nome": ""})["nome"] == pj.PILAR_EXEMPLO["nome"]


def test_normalizar_mantem_em_branco():
    p = pj.normalizar_pilar({"b": "", "h": None, "laje": {"fck": None, "dx": "abc",
                                                          "rho_x": float("nan"), "h": "20"}})
    assert p["b"] is None and p["h"] is None
    assert p["laje"]["fck"] is None and p["laje"]["dx"] is None and p["laje"]["rho_x"] is None
    assert p["laje"]["h"] == 20.0
    # linhas de tabela: nome padrão, números em branco valem zero; furos ficam em branco
    p = pj.normalizar_pilar({"carregamentos": [[None, "8", None], ["", 2.0, 1.0, 1.0], "x"],
                             "furos": [[20.0, None], "x"]})
    assert p["carregamentos"] == [["C1", 8.0, 0.0, 0.0], ["C2", 2.0, 1.0, 1.0]]
    assert p["furos"] == [[20.0, None, None, None]]
    assert pj.furos(p) == []                # abertura incompleta não entra no cálculo


def test_fck_em_branco_da_mensagem_sem_excecao():
    res, erro = pj.calcular_pilar(pj.normalizar_pilar({"laje": {"fck": ""}}), NBR)
    assert res is None
    assert erro == "Informe um valor maior que zero para o fck da laje"
    res, erro = pj.calcular_pilar(pilar(fck=None), NBR)
    assert res is None and "fck" in erro


@pytest.mark.parametrize("campo, valor", [
    (("secao",), "quadrada"), (("posicao",), "meio_da_laje"), (("laje", "modo_d"), "medir"),
    (("laje", "modo_pd"), "cabo"), (("laje", "camada_externa"), "z"),
    (("puncao", "tipo"), "grampo")])
def test_normalizar_recusa_opcoes_invalidas(campo, valor):
    d = copy.deepcopy(pj.PILAR_EXEMPLO)
    alvo = d
    for parte in campo[:-1]:
        alvo = alvo[parte]
    alvo[campo[-1]] = valor
    p = pj.normalizar_pilar(d)
    padrao, obtido = pj.PILAR_EXEMPLO, p
    for parte in campo:
        padrao, obtido = padrao[parte], obtido[parte]
    assert obtido == padrao


def test_normalizar_aceita_opcoes_validas():
    p = pj.normalizar_pilar({"secao": pj.CIRCULAR, "posicao": "canto_inf_dir",
                             "laje": {"modo_d": pj.COBRIMENTO, "modo_pd": pj.FORCA_PD,
                                      "camada_externa": "y", "protendida": 1},
                             "puncao": {"tipo": pm.STUD}})
    assert (p["secao"], p["posicao"]) == (pj.CIRCULAR, "canto_inf_dir")
    assert (p["laje"]["modo_d"], p["laje"]["modo_pd"]) == (pj.COBRIMENTO, pj.FORCA_PD)
    assert p["laje"]["camada_externa"] == "y" and p["laje"]["protendida"] is True
    assert p["puncao"]["tipo"] == pm.STUD


# ---------------------------------------------------------------- altura útil


def test_alturas_uteis_informadas():
    assert pj.alturas_uteis(pilar(dx=15.0, dy=14.0)) == (15.0, 14.0)
    assert pj.alturas_uteis(pilar(dx=15.0, dy=None)) == (15.0, 15.0)     # dy em branco = dx
    with pytest.raises(pj.ErroEntrada, match="dx"):
        pj.alturas_uteis(pilar(dx=None))


@pytest.mark.parametrize("externa, esperado", [("x", (14.7, 13.7)), ("y", (13.7, 14.7))])
def test_alturas_uteis_pelo_cobrimento(externa, esperado):
    # D19: o estribo Ø8 do exemplo envolve as barras negativas, c efetivo = 2,0 + 0,8 cm
    p = pilar(modo_d=pj.COBRIMENTO, h=18.0, cobrimento=2.0, neg_x_phi=10.0, neg_y_phi=10.0,
              camada_externa=externa)
    assert p["puncao"] == {"tipo": pm.ESTRIBO, "phi": 8.0}
    assert pj.alturas_uteis(p) == pytest.approx(esperado)
    # a altura útil chega à rotina de cálculo
    e = pj.entrada_do_pilar(p, NBR)
    assert (e.laje.dx, e.laje.d_y) == pytest.approx(esperado)
    assert calcular(p).d == pytest.approx(14.2)


@pytest.mark.parametrize("puncao", [{"tipo": pm.STUD, "phi": 10.0}, None,
                                    {"tipo": pm.ESTRIBO, "phi": None}])
def test_alturas_uteis_pelo_cobrimento_sem_estribo(puncao):
    """Studs (a cabeça não envolve as barras), pilar sem a armadura (legenda da tela) e estribo
    sem bitola: a camada externa fica a c + Ø/2."""
    p = pilar(modo_d=pj.COBRIMENTO, h=18.0, cobrimento=2.0, neg_x_phi=10.0, neg_y_phi=10.0)
    if puncao is None:
        p = {"laje": p["laje"]}
    else:
        p["puncao"] = puncao
    assert pj.alturas_uteis(p) == pytest.approx((15.5, 14.5))
    if puncao and puncao["tipo"] == pm.STUD:
        assert calcular(p).d == pytest.approx(15.0)


def test_alturas_uteis_pelo_cobrimento_com_bitolas_diferentes():
    p = pilar(modo_d=pj.COBRIMENTO, h=20.0, cobrimento=2.5, neg_x_phi=12.5, neg_y_phi=8.0,
              camada_externa="x")
    assert pj.alturas_uteis(p) == pytest.approx((20 - 3.3 - 0.625, 20 - 3.3 - 1.25 - 0.4))
    p["laje"]["neg_y_phi"] = None
    with pytest.raises(pj.ErroEntrada, match="cobrimento"):
        pj.alturas_uteis(p)


@pytest.mark.parametrize("campo, valor, texto", [("neg_x_phi", -10.0, "bitolas"),
                                                 ("neg_y_phi", 0.0, "bitolas"),
                                                 ("cobrimento", -1.0, "negativo")])
def test_alturas_uteis_recusa_bitola_ou_cobrimento_fora_do_dominio(campo, valor, texto):
    p = pilar(modo_d=pj.COBRIMENTO, **{campo: valor})
    with pytest.raises(pj.ErroEntrada, match=texto):
        pj.alturas_uteis(p)
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and texto in erro


def test_altura_util_maior_que_a_laje():
    res, erro = pj.calcular_pilar(pilar(dx=18.0), NBR)
    assert res is None and "menor que a espessura" in erro


# ---------------------------------------------------------------- unidades


def test_unidades_das_cargas():
    crit = NBR.com(kn_por_tf=9.80665, gama_f=1.5)
    kn = crit.kn_por_tf
    p = pilar()
    p["carregamentos"] = [["C1", 8.0, 7.0, 5.0], ["C2", 4.0, -2.0, None]]
    e = pj.entrada_do_pilar(p, crit)
    # a entrada guarda tf e tf·m como digitados (momento em branco vale zero)
    assert [(c.nome, c.fk, c.mxk, c.myk) for c in e.carregamentos] == [
        ("C1", 8.0, 7.0, 5.0), ("C2", 4.0, -2.0, 0.0)]
    esf = calc.esforcos_de_calculo(e)
    assert esf[0].f == pytest.approx(1.5 * 8.0 * kn)                     # kN
    assert esf[0].fk == pytest.approx(8.0 * kn)
    assert esf[0].m["y"] == pytest.approx(1.5 * 7.0 * kn * 100.0)        # Mx: kN·cm, e em y
    assert esf[0].m["x"] == pytest.approx(1.5 * 5.0 * kn * 100.0)        # My: kN·cm, e em x
    assert esf[1].m["y"] == pytest.approx(-1.5 * 2.0 * kn * 100.0)       # sinal mantido
    assert esf[1].m["x"] == 0.0


def test_carregamentos_sem_fk_e_nomes():
    p = pilar()
    p["carregamentos"] = [["", 8.0, None, 0.0]]
    cargas = pj.carregamentos(p)        # nome padrão; momento em branco vale zero
    assert [(c.nome, c.fk, c.mxk, c.myk) for c in cargas] == [("C1", 8.0, 0.0, 0.0)]
    # linha sem Fk não é ignorada em silêncio: o cálculo pede o valor
    p["carregamentos"] = [["", 8.0, 0.0, 0.0], ["C2", None, 1.0, None]]
    with pytest.raises(pj.ErroEntrada, match="Fk no carregamento C2"):
        pj.carregamentos(p)
    assert pj.normalizar_pilar(p)["carregamentos"][1] == ["C2", None, 1.0, 0.0]
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and erro == "Informe Fk no carregamento C2"
    p["carregamentos"] = []
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and "carregamento" in erro


def test_p_sen_em_tf_convertido_para_kn():
    crit = NBR.com(kn_por_tf=9.81)
    p = pilar(protendida=True, modo_pd=pj.FORCA_PD, p_sen=3.0, tau_pd=0.7)
    e = pj.entrada_do_pilar(p, crit)
    assert e.laje.p_sen == pytest.approx(3.0 * 9.81)
    assert e.laje.tau_pd == 0.0                   # só o modo escolhido entra
    p["laje"]["modo_pd"] = pj.TAU_PD
    e = pj.entrada_do_pilar(p, crit)
    assert (e.laje.tau_pd, e.laje.p_sen) == (0.7, 0.0)


# ---------------------------------------------------------------- ρ


def test_rho_digitado_e_pelas_barras():
    digitado = calcular(pilar(rho_digitado=True, rho_x=0.3, rho_y=0.3))
    assert digitado.rho * 100 == pytest.approx(0.3)
    assert digitado.entrada.laje.neg_x == [] and digitado.entrada.laje.rho_x == 0.3
    for crit in (NBR, pm.CRITERIOS_ALTERNATIVO):
        barras = calcular(pilar(rho_digitado=False, rho_x=0.9, rho_y=0.9), crit)
        assert barras.entrada.laje.rho_x is None
        assert barras.entrada.laje.neg_x == [calc.Barras(10.0, 18.0)]
        assert round(barras.rho_x * 100, 3) == 0.291           # Ø10 c/18, d = 15 cm
        assert round(barras.rho * 100, 3) == 0.291
        assert barras.rho_x == pytest.approx(math.pi * 0.25 / 0.18 / (100 * 15))


def test_rho_sem_dados_da_mensagem():
    res, erro = pj.calcular_pilar(pilar(rho_digitado=False, neg_x_phi=None), NBR)
    assert res is None and "armadura negativa" in erro
    res, erro = pj.calcular_pilar(pilar(rho_digitado=True, rho_y=None), NBR)
    assert res is None and "ρy" in erro


# ---------------------------------------------------------------- protensão


def test_laje_nao_protendida_ignora_sigma_cp_e_tau_pd():
    base = calcular(pilar())
    for modo in (pj.TAU_PD, pj.FORCA_PD):
        p = pilar(protendida=False, sigma_cp_x=2.0, sigma_cp_y=2.5, modo_pd=modo, tau_pd=0.5,
                  p_sen=3.0)
        e = pj.entrada_do_pilar(p, NBR)
        assert (e.laje.sigma_cp_x, e.laje.sigma_cp_y, e.laje.tau_pd, e.laje.p_sen) == (0, 0, 0, 0)
        res = calcular(p)
        assert (res.c.tau_sd, res.c1.tau_sd, res.tau_rd1) == (base.c.tau_sd, base.c1.tau_sd,
                                                              base.tau_rd1)
    p = pilar(protendida=True, sigma_cp_x=2.0, sigma_cp_y=2.5, modo_pd=pj.TAU_PD, tau_pd=0.5)
    e = pj.entrada_do_pilar(p, NBR)
    assert (e.laje.sigma_cp_x, e.laje.sigma_cp_y, e.laje.tau_pd) == (2.0, 2.5, 0.5)
    res = calcular(p)
    assert res.sigma_cp == pytest.approx(2.25)
    assert res.tau_rd1 > base.tau_rd1 and res.c1.tau_sd < base.c1.tau_sd
    # protendida com campos em branco: valem zero
    e = pj.entrada_do_pilar(pilar(protendida=True, sigma_cp_x=None, tau_pd=None), NBR)
    assert (e.laje.sigma_cp_x, e.laje.tau_pd) == (0.0, 0.0)


# ---------------------------------------------------------------- seção circular


def test_pilar_circular():
    p = pilar()
    p["secao"], p["diametro"] = pj.CIRCULAR, 40.0
    res = calcular(p)
    assert res.entrada.pilar.circular and res.entrada.pilar.diametro == 40.0
    p["diametro"] = None
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and "diâmetro" in erro


@pytest.mark.parametrize("posicao", [k for k in pm.POSICOES if k != "interno"])
def test_pilar_circular_de_borda_ou_canto_da_mensagem(posicao):
    p = pilar()
    p["secao"], p["posicao"] = pj.CIRCULAR, posicao
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None
    assert "circular" in erro and erro[0].isupper()


def test_dimensoes_em_branco_dao_mensagem():
    for chave, texto in (("b", "dimensão b"), ("h", "dimensão h")):
        p = pilar()
        p[chave] = None
        res, erro = pj.calcular_pilar(p, NBR)
        assert res is None and texto in erro


# ---------------------------------------------------------------- arquivo de projeto


OBRA = {"obra": "Edifício Ipê", "cliente": "Construtora Ação", "local": "Goiânia/GO",
        "empresa": "Bispo Engenharia", "responsavel": "Eng. Fulano", "registro": "CREA 123"}


def pilares_variados() -> list[dict]:
    p1 = pj.novo_pilar("P1")
    p2 = pj.novo_pilar("P2")
    p2["secao"], p2["diametro"] = pj.CIRCULAR, 45.0
    p2["puncao"] = {"tipo": pm.STUD, "phi": 10.0}
    p3 = pj.novo_pilar("P3")
    p3["posicao"] = "canto_inf_dir"
    p3["furos"] = [[20.0, 10.0, 60.0, 0.0], [15.0, 15.0, None, 5.0]]
    p3["carregamentos"] = [["C1", 8.0, 7.0, 5.0], ["Vento", 2.5, -1.5, 0.75]]
    p3["laje"].update(modo_d=pj.COBRIMENTO, camada_externa="y", rho_digitado=False,
                      protendida=True, modo_pd=pj.FORCA_PD, p_sen=4.0, sigma_cp_x=1.5,
                      fck=None)
    return [p1, p2, p3]


@pytest.mark.parametrize("crit", [NBR, pm.CRITERIOS_ALTERNATIVO,
                                  NBR.com(so=5.0, sr=10.0, fywd_stud=(280.0, 435.0),
                                          kn_por_tf=9.80665, alternar_sinais=True)])
def test_projeto_ida_e_volta_pelo_json(crit):
    pilares = pilares_variados()
    d = pj.projeto_para_dict(OBRA, crit, pilares, 2)
    assert d["app"] == "CalcPunc" and d["versao"] == pm.VERSAO
    texto = json.dumps(d, ensure_ascii=False, indent=2)
    avisos = []
    obra, crit2, pilares2, ativo = pj.projeto_de_dict(json.loads(texto), avisos)
    assert avisos == []                         # o que o app grava ele lê sem aviso
    assert obra == OBRA
    assert crit2 == crit
    assert pilares2 == [pj.normalizar_pilar(p) for p in pilares]
    assert [p["nome"] for p in pilares2] == ["P1", "P2", "P3"]
    assert pilares2[2]["furos"][1] == [15.0, 15.0, None, 5.0]
    assert pilares2[2]["laje"]["fck"] is None
    assert ativo == 2
    # os resultados também voltam iguais
    for antes, depois in zip(pilares, pilares2):
        r1, e1 = pj.calcular_pilar(antes, crit)
        r2, e2 = pj.calcular_pilar(depois, crit)
        assert e1 == e2
        if r1 is not None:
            assert (r1.c.tau_sd, r1.c1.tau_sd) == (r2.c.tau_sd, r2.c1.tau_sd)


def test_projeto_de_dict_completa_obra_e_criterios():
    obra, crit, pilares, ativo = pj.projeto_de_dict({"obra": {"obra": 12, "outra": "x",
                                                              "cliente": None}})
    assert obra == {**pj.OBRA_EXEMPLO, "obra": "12"}
    assert crit == NBR
    assert pilares == [pj.novo_pilar("P1")] and ativo == 0
    _, crit, _, _ = pj.projeto_de_dict({"criterios": {"gama_f": 1.5, "inexistente": 1}})
    assert crit == NBR.com(gama_f=1.5)


@pytest.mark.parametrize("d", [{"app": "FundaCalc"}, {"app": "FundaCalc", "pilares": []}, [],
                               "projeto", None, 3])
def test_projeto_de_dict_recusa_outro_app(d):
    with pytest.raises(pj.ErroEntrada, match="PunçãoCalc"):
        pj.projeto_de_dict(d)


def test_lista_de_pilares_vazia_vira_um_pilar_padrao():
    for pilares in ([], None, ["texto", 3]):
        _, _, lista, ativo = pj.projeto_de_dict({"app": "CalcPunc", "pilares": pilares})
        assert lista == [pj.novo_pilar("P1")] and ativo == 0


@pytest.mark.parametrize("ativo, esperado", [(1, 1), (2, 2), (3, 0), (-1, 0), ("1", 0),
                                             (1.0, 0), (None, 0)])
def test_ativo_fora_da_lista_volta_a_zero(ativo, esperado):
    d = pj.projeto_para_dict(OBRA, NBR, pilares_variados())
    d["ativo"] = ativo
    assert pj.projeto_de_dict(d)[3] == esperado


@pytest.mark.parametrize("nomes, esperado", [
    ([], "P1"), (["P1"], "P2"), (["P1", "P2"], "P3"), (["P1", "P3"], "P4"), (["P2"], "P3"),
    (["A", "B"], "P3"), (["P3", "P4", "X"], "P5")])
def test_proximo_nome_pula_os_usados(nomes, esperado):
    assert pj.proximo_nome([pj.novo_pilar(n) for n in nomes]) == esperado


@pytest.mark.parametrize("campo, valor", [("obra", "Edifício"), ("criterios", [1, 2]),
                                          ("pilares", {"P1": {}})])
def test_secoes_do_projeto_em_formato_invalido_dao_mensagem(campo, valor):
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    d[campo] = valor
    with pytest.raises(pj.ErroEntrada, match="formato inválido"):
        pj.projeto_de_dict(d)


@pytest.mark.parametrize("campo, valor", [("laje", [18, 30]), ("carregamentos", "C1"),
                                          ("furos", {"x": 1}), ("puncao", "estribo")])
def test_partes_do_pilar_em_formato_invalido_dao_mensagem(campo, valor):
    p = pj.novo_pilar("P7")
    p[campo] = valor
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    d["pilares"].append(p)
    with pytest.raises(pj.ErroEntrada, match="pilar P7: .* formato inválido"):
        pj.projeto_de_dict(d)


def test_opcoes_de_tipo_errado_nao_quebram_a_leitura():
    p = pj.normalizar_pilar({"secao": ["circular"], "posicao": {"a": 1},
                             "laje": {"modo_d": ["x"], "rho_digitado": "sim"},
                             "puncao": {"tipo": ["stud"]}})
    assert (p["secao"], p["posicao"]) == (pj.RETANGULAR, "interno")
    assert p["laje"]["modo_d"] == pj.INFORMAR and p["laje"]["rho_digitado"] is True
    assert p["puncao"]["tipo"] == pm.ESTRIBO


def test_criterios_invalidos_voltam_ao_padrao_com_aviso():
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    d["criterios"].update(gama_c="1,4", h_fywd=[35, 15], so=-1, linhas_minimas=2)
    avisos = []
    _, crit, _, _ = pj.projeto_de_dict(d, avisos)
    assert crit == NBR.com(linhas_minimas=2)
    assert len(avisos) == 1 and "γc" in avisos[0] and "espessuras do fywd" in avisos[0]
    assert pj.projeto_de_dict(pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")]), avisos)
    assert len(avisos) == 1                     # projeto válido não gera aviso


# ---------------------------------------------------------------- revisão da fase 2


@pytest.mark.parametrize("posicao", ["interno", "borda_superior", "canto_sup_esq"])
def test_fk_negativo_e_erro_de_entrada(posicao):
    """eng-2 e rob-1: com Fk negativo τSd caía, a armadura era dispensada e o pilar atendia."""
    p = pilar()
    p["posicao"] = posicao
    p["carregamentos"] = [["C1", 8.0, 7.0, 5.0], ["Sucção", -8.0, 7.0, 5.0]]
    with pytest.raises(pj.ErroEntrada, match="Fk negativo no carregamento Sucção"):
        pj.carregamentos(p)
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and erro.startswith("Fk negativo no carregamento Sucção: ")
    p["carregamentos"] = [["C1", 0.0, 0.0, 0.0]]           # Fk = 0 continua aceito
    assert calcular(p).c1.tau_sd == 0.0


@pytest.mark.parametrize("linha", [[20.0, 20.0, 50.0, None], [20.0, 20.0, None, None],
                                   [20.0, None, 50.0, 0.0], [None, None, None, 0.0]])
def test_abertura_incompleta_e_erro_de_entrada(linha):
    """eng-3 e rob-3: a linha meio preenchida sumia do cálculo (C′ 0,90 → 0,83 MPa)."""
    p = pilar()
    p["furos"] = [[20.0, 20.0, 50.0, 0.0], linha]
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None
    assert erro == "Abertura 2: preencha a largura, a altura e o x e o y do centro (cm)"
    assert len(pj.furos(p)) == 1                # a contagem segue só com as linhas completas
    p["furos"] = [[20.0, 20.0, 50.0, 0.0], [None] * 4]      # linha em branco não conta
    assert round(calcular(p).c1.tau_sd, 2) == 0.90


@pytest.mark.parametrize("posicao, furo", [
    ("borda_superior", [30.0, 20.0, 0.0, 40.0]),           # toda acima de y = h/2 = 10
    ("borda_superior", [30.0, 20.0, 0.0, 20.0]),           # encosta na borda por fora
    ("borda_inferior", [30.0, 20.0, 0.0, -40.0]),
    ("borda_esquerda", [20.0, 20.0, -60.0, 30.0]),
    ("canto_inf_dir", [20.0, 10.0, 60.0, 0.0]),            # além da borda direita (x = 25)
    ("canto_sup_esq", [20.0, 20.0, 10.0, 50.0])])
def test_abertura_fora_da_laje_e_erro_de_entrada(posicao, furo):
    """des-3: abertura toda além de uma borda livre era aceita e desenhada como se contasse."""
    p = pilar()
    p["posicao"], p["furos"] = posicao, [furo]
    res, erro = pj.calcular_pilar(p, NBR)
    assert res is None and erro.startswith("Abertura 1: fica toda além da borda livre")


@pytest.mark.parametrize("posicao, furo", [
    ("borda_superior", [30.0, 20.0, 50.0, 5.0]),           # cruza a borda: parte na laje
    ("borda_esquerda", [20.0, 20.0, 40.0, 45.0]),
    ("canto_inf_dir", [20.0, 20.0, -60.0, 50.0]),
    ("interno", [30.0, 20.0, 0.0, 40.0])])                 # interno não tem borda livre
def test_abertura_dentro_da_laje_continua_aceita(posicao, furo):
    p = pilar()
    p["posicao"], p["furos"] = posicao, [furo]
    assert calcular(p) is not None


def test_fck_acima_de_90_e_erro_de_entrada():
    """rob-13: fck 300 (vírgula esquecida) dava τRd2 negativo e mandava aumentar o fck."""
    assert calcular(pilar(fck=90.0)).tau_rd2 > 0.0
    res, erro = pj.calcular_pilar(pilar(fck=300.0), NBR)
    assert res is None and erro.startswith("O fck acima de 90 MPa está fora")


@pytest.mark.parametrize("valor", [True, False, float("inf"), float("-inf"), "inf", "1e999",
                                   10 ** 400, float("nan"), [1], {"a": 1}])
def test_numero_invalido_fica_em_branco(valor):
    """rob-8 e est-6: booleano, infinito e inteiro enorme ficam em branco, sem exceção."""
    assert pj._numero(valor) is None
    assert pj._numero(valor, 0.0) == 0.0
    assert pj._numero("2,5") is None and pj._numero(" 2.5 ") == 2.5


def test_arquivo_com_numeros_enormes_abre_e_calcula_sem_excecao():
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    d["pilares"][0]["b"] = 10 ** 400
    d["pilares"][0]["laje"]["fck"] = float("inf")
    d["criterios"]["gama_f"] = 10 ** 400
    avisos = []
    _, crit, pilares, _ = pj.projeto_de_dict(d, avisos)
    assert crit == NBR and any("γf" in a for a in avisos)
    assert pilares[0]["b"] is None and pilares[0]["laje"]["fck"] is None
    res, erro = pj.calcular_pilar(pilares[0], crit)
    assert res is None and "dimensão b" in erro


@pytest.mark.parametrize("campo, valor", [("pos_x_s", 1e-320), ("pos_x_phi", 1e308)])
def test_valor_absurdo_vira_mensagem_e_nao_excecao(campo, valor):
    """rob-4 e rob-8: OverflowError e ZeroDivisionError da rotina viram mensagem."""
    res, erro = pj.calcular_pilar(pilar(**{campo: valor}), NBR)
    assert res is None and erro.startswith("Valores fora da faixa de cálculo")


def test_d_pequeno_reprova_pelos_espacamentos_sem_excecao():
    """rob-4: d < 4/3 cm dava sr = 0 e ZeroDivisionError em τRd3."""
    res = calcular(pilar(dx=1.0, dy=1.0))
    a = res.armadura
    assert (a.so, a.sr) == (1.0, 1.0) and not a.ok and not res.ok
    assert "so = 1 cm excede 0,5d = 0,5 cm (Fig. 19.9)." in res.erros
    assert "sr = 1 cm excede 0,75d = 0,75 cm (19.5.3.3)." in res.erros


def test_normalizar_avisa_opcoes_invalidas_e_linhas_ignoradas():
    """rob-9: arquivo editado à mão trocava opções e descartava linhas sem aviso."""
    avisos = []
    p = pj.normalizar_pilar({"nome": "P1", "posicao": "borda_sup", "secao": "Circular",
                             "laje": {"modo_d": "medir", "rho_digitado": "sim",
                                      "camada_externa": "z", "modo_pd": None,
                                      "protendida": 1},
                             "puncao": {"tipo": "studs"},
                             "carregamentos": [["C1", 8, 7, 5], {"nome": "C2", "Fk": 40}],
                             "furos": [{"largura": 60}, [20, 20, 50, 0]]}, avisos)
    assert (p["posicao"], p["secao"], p["puncao"]["tipo"]) == ("interno", pj.RETANGULAR,
                                                               pm.ESTRIBO)
    assert p["laje"]["protendida"] is True              # 1 vale como verdadeiro, sem aviso
    assert p["carregamentos"] == [["C1", 8.0, 7.0, 5.0]] and p["furos"] == [[20, 20, 50, 0]]
    assert len(avisos) == 1
    aviso = avisos[0]
    assert aviso.startswith("pilar P1: ")
    for trecho in ('valor "borda_sup" da posição não reconhecido, usado o padrão (Pilar interno)',
                   'valor "Circular" da seção', 'valor "medir" da altura útil',
                   'valor "sim" da opção «Informar ρx e ρy»', 'valor "z" da camada externa',
                   "valor null dos cabos inclinados", 'valor "studs" do tipo de armadura',
                   "carregamento 2 ignorado", "abertura 1 ignorada"):
        assert trecho in aviso, trecho
    # sem lista de avisos, nada muda; pilar válido não gera aviso
    assert pj.normalizar_pilar({"posicao": "x"}) == pj.PILAR_EXEMPLO
    avisos = []
    pj.normalizar_pilar(pj.novo_pilar("P2"), avisos)
    assert avisos == []


def test_projeto_de_dict_avisa_itens_ignorados_e_mantem_o_ativo():
    pilares = pilares_variados()
    d = pj.projeto_para_dict(OBRA, NBR, pilares, 2)
    d["pilares"].insert(0, "P0")
    d["pilares"].insert(2, ["P9"])
    d["ativo"] = 4                              # o P3, depois de dois itens inválidos
    d["pilares"][1]["posicao"] = "borda_sup"
    avisos = []
    _, _, lista, ativo = pj.projeto_de_dict(d, avisos)
    assert [p["nome"] for p in lista] == ["P1", "P2", "P3"] and ativo == 2
    assert "item 1 da lista de pilares ignorado (não é um pilar)" in avisos
    assert "item 3 da lista de pilares ignorado (não é um pilar)" in avisos
    assert any(a.startswith("pilar P1: ") and "posição" in a for a in avisos)
    avisos = []
    _, _, lista, ativo = pj.projeto_de_dict({"pilares": ["P1", 3]}, avisos)
    assert lista == [pj.novo_pilar("P1")] and ativo == 0
    assert avisos[-1] == "nenhum pilar válido no arquivo: aberto o pilar de exemplo P1"


@pytest.mark.parametrize("unidades", [{"forca": "kN"}, {"momento": "kN·m"},
                                      {"comprimento": "m"}, {"bitola": "cm"}, "tf", ["tf"]])
def test_unidades_diferentes_recusam_o_arquivo(unidades):
    """rob-11: o arquivo em kN era lido como tf."""
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    d["unidades"] = {**pj.UNIDADES, **unidades} if isinstance(unidades, dict) else unidades
    with pytest.raises(pj.ErroEntrada, match="unidades do arquivo"):
        pj.projeto_de_dict(d)


def test_unidades_iguais_ou_ausentes_e_versao_mais_nova():
    d = pj.projeto_para_dict(OBRA, NBR, [pj.novo_pilar("P1")])
    assert d["unidades"] == pj.UNIDADES
    for unidades in (None, {}, {"forca": "tf"}, {**pj.UNIDADES, "tensao": "MPa"}):
        d["unidades"] = unidades
        avisos = []
        pj.projeto_de_dict(d, avisos)
        assert avisos == []
    for versao, avisa in (("9.0.0", True), ("1.0.2", True), (pm.VERSAO, False),
                          ("1.0.0", False), ("abc", False), (3, False), (None, False)):
        d["versao"] = versao
        avisos = []
        pj.projeto_de_dict(d, avisos)
        assert bool(avisos) is avisa, versao
        if avisa:
            assert avisos == [f"arquivo gravado por uma versão mais nova do PunçãoCalc ({versao}): "
                              "campos desconhecidos foram ignorados"]


ANTIGOS = ("detalhe_estribo", "phi_porta_estribo", "prolongamento_porta_estribo",
           "gancho_fechado_fator_phi", "gancho_fechado_minimo")


@pytest.mark.parametrize("crit, esperado, aviso", [
    (pm.CRITERIOS_ALTERNATIVO, pm.CRITERIOS_ALTERNATIVO, True),
    (pm.CRITERIOS_NBR, pm.CRITERIOS_NBR, False),
    (pm.CRITERIOS_ALTERNATIVO.com(fyk=600.0), pm.CRITERIOS_ALTERNATIVO.com(fyk=600.0), True),
])
def test_arquivo_antigo_alternativo_fica_com_pente(crit, esperado, aviso):
    """R3: um arquivo gravado antes do D26 (sem detalhe_estribo) com o conjunto alternativo abre
    com os estribos em pente, como nesse conjunto (e continua no conjunto alternativo); com o
    conjunto NBR, fica com o padrão, estribos fechados."""
    d = pj.projeto_para_dict(pj.OBRA_EXEMPLO, crit, [pj.novo_pilar("P1")])
    for campo in ANTIGOS:
        d["criterios"].pop(campo)
    avisos = []
    _, lido, _, _ = pj.projeto_de_dict(d, avisos)
    assert lido == esperado
    assert any("versão anterior" in a for a in avisos) == aviso
    # com o campo gravado, vale o do arquivo
    d = pj.projeto_para_dict(pj.OBRA_EXEMPLO, pm.CRITERIOS_ALTERNATIVO.com(detalhe_estribo=pm.FECHADO),
                             [pj.novo_pilar("P1")])
    assert pj.projeto_de_dict(d)[1].detalhe_estribo == pm.FECHADO
