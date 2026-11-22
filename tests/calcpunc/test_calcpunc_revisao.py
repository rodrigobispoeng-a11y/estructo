"""Casos da revisão independente da fase 1 (um teste por defeito corrigido)."""

import math

import pytest

from estructo.puncao.calcpunc import calculo as calc
from estructo.puncao.calcpunc import geometria as geo
from estructo.puncao.calcpunc import parametros as pm
from exemplos_calcpunc import entrada_exemplo

NBR = pm.CRITERIOS_NBR


def test_carregamentos_com_o_mesmo_nome_entram_todos_na_envoltoria():
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento(fk=8.0, mxk=7.0, myk=5.0), calc.Carregamento(fk=2.0)]
    r = calc.calcular(e)
    assert list(r.por_carregamento) == ["Carregamento 1", "Carregamento 1 (2)"]
    referencia = calc.calcular(entrada_exemplo("interno", NBR))
    assert r.c1.tau_sd == pytest.approx(referencia.c1.tau_sd)
    assert r.precisa_armadura


def test_tau_pd_digitado_e_recalculado_em_cada_contorno():
    tau_pd = 0.10
    a = calc.calcular(entrada_exemplo("interno", NBR, tau_pd=tau_pd))
    assert a.c1.tau_pd == pytest.approx(tau_pd)                 # vale para C'
    for c in a.armadura.contornos:                              # e cai com o u de cada C''
        assert c.tau_pd == pytest.approx(tau_pd * a.c1.u / c.u)
    p_sen = tau_pd * a.c1.u * a.d / 10.0
    b = calc.calcular(entrada_exemplo("interno", NBR, p_sen=p_sen))
    assert b.c1.tau_sd == pytest.approx(a.c1.tau_sd)
    assert [c.tau_sd for c in b.armadura.contornos] == pytest.approx(
        [c.tau_sd for c in a.armadura.contornos])
    with pytest.raises(ValueError):
        calc.calcular(entrada_exemplo("interno", NBR, tau_pd=0.1, p_sen=10.0))


def test_so_e_sr_acima_do_limite_reprovam():
    r = calc.calcular(entrada_exemplo("interno", NBR.com(so=12.0, sr=20.0)))
    assert not r.armadura.ok and not r.ok
    assert any("0,5d" in m for m in r.erros) and any("0,75d" in m for m in r.erros)


def test_colapso_sem_armadura_inferior_nao_e_aprovado():
    r = calc.calcular(entrada_exemplo("interno", NBR, pos_x=None, pos_y=None))
    assert not r.colapso.verificado and not r.ok
    assert any("19.5.4" in m and "não verificado" in m for m in r.erros)
    lp = calc.calcular(entrada_exemplo("interno", pm.CRITERIOS_ALTERNATIVO, pos_x=None, pos_y=None))
    assert lp.colapso is None


def test_abertura_que_elimina_u_estrela_nao_quebra_o_calculo():
    e = entrada_exemplo("canto_sup_esq", NBR)
    e.pilar = calc.Pilar("P", 80.0, 20.0, posicao="canto_sup_esq")
    e.furos = [geo.Furo(97.5, -52.5, 105.0, 115.0)]
    r = calc.calcular(e)
    assert r.c1.u == 0.0 and not r.c1.ok and not r.ok
    assert any("eliminam todo o perímetro" in m for m in r.erros)


def test_abertura_invadindo_o_pilar_e_recusada():
    e = entrada_exemplo("borda_esquerda", NBR)
    e.furos = [geo.Furo(0.0, 0.0, 200.0, 4.0)]
    with pytest.raises(ValueError):
        calc.calcular(e)
    e = entrada_exemplo("interno", NBR)
    e.pilar = calc.Pilar("P", diametro=40.0)
    e.furos = [geo.Furo(25.0, 0.0, 20.0, 10.0)]                  # entra 5 cm no círculo
    with pytest.raises(ValueError):
        calc.calcular(e)


@pytest.mark.parametrize("angulos", [(0.05,), tuple(0.05 + k * math.pi / 2 for k in range(4))])
def test_aberturas_estreitas_sao_descontadas_no_pilar_circular(angulos):
    furos = [geo.Furo(100 * math.cos(a), 100 * math.sin(a), 5.0, 5.0) for a in angulos]
    contorno = geo.aplicar_furos(geo.contorno_circular(40.0, 30.0), furos, 0, 0, 15.0, 40.0)
    esperado = 2 * math.pi * 50 - sum(2 * f.setor()[1] * 50 for f in furos)
    assert contorno.comprimento == pytest.approx(esperado)
    assert contorno.comprimento == pytest.approx(311.537 if len(furos) == 1 else 303.668,
                                                 abs=1e-3)


def test_corte_exato_confere_com_amostragem_densa():
    c = geo.contorno_retangular(300.0, 30.0, 30.0)
    furo = geo.Furo(2.34, 100.0, 2.0, 2.0)
    centro, meia = furo.setor()
    cortado = geo.remover_setor(c, centro, meia)
    n, fica = 200_000, 0.0
    for p in c.pecas:
        for i in range(n):
            x, y = p.ponto((i + 0.5) / n)
            if abs(geo._ang_rel(math.atan2(y, x), centro)) >= meia:
                fica += p.comprimento / n
    assert cortado.comprimento == pytest.approx(fica, abs=1e-3)
    assert cortado.comprimento < c.comprimento - 0.5


def test_excentricidade_sem_aberturas_quando_o_criterio_pede():
    sem = calc.calcular(entrada_exemplo("borda_esquerda", NBR))
    e = entrada_exemplo("borda_esquerda", NBR.com(furos_na_excentricidade=False))
    e.furos = [geo.Furo(40.0, 45.0, 20.0, 20.0)]
    r = calc.calcular(e)
    perp = next(p for p in r.c1.parcelas if p.papel == "perpendicular")
    perp_sem = next(p for p in sem.c1.parcelas if p.papel == "perpendicular")
    assert perp.e_estrela == pytest.approx(perp_sem.e_estrela)
    assert r.c1.u < sem.c1.u                                    # u* continua descontado


def test_rotulo_da_alternancia_mostra_o_sinal_real():
    e = entrada_exemplo("borda_superior", NBR.com(alternar_sinais=True))
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=-7.0, myk=5.0)]
    r = calc.calcular(e)
    governante = next(x for x in r.esforcos if x.nome == r.c1.esforco)
    assert "−Mx" in r.c1.esforco and governante.m["y"] < 0
    e.carregamentos = [calc.Carregamento("C1", fk=8.0, mxk=0.0, myk=5.0)]
    assert len(calc.calcular(e).esforcos) == 2                  # sem variantes repetidas


def test_linhas_sem_solucao_nao_informam_o_minimo():
    r = calc.calcular(entrada_exemplo("canto_sup_esq", NBR.com(max_linhas=5)))
    a = r.armadura
    assert a.linhas_calculo == 0 and not a.ok and not r.ok
    assert a.n_linhas == len(a.contornos) == 5


def test_taxa_nula_e_recusada():
    with pytest.raises(ValueError):
        calc.calcular(entrada_exemplo("interno", NBR, rho_x=0.0, rho_y=0.0))



def test_mensagens_com_virgula_decimal():
    r = calc.calcular(entrada_exemplo("interno", NBR.com(so=8.0, sr=12.0)))
    assert "so = 8 cm excede 0,5d = 7,5 cm (Fig. 19.9)." in r.erros
    assert "sr = 12 cm excede 0,75d = 11,25 cm (19.5.3.3)." in r.erros
    r = calc.calcular(entrada_exemplo("canto_sup_esq", NBR))
    assert any("3,14 cm² < 3,31 cm²" in m for m in r.erros), r.erros


def test_relatorio_texto_com_contorno_eliminado_pelas_aberturas():
    from estructo.puncao.calcpunc import relatorio_texto
    e = entrada_exemplo("canto_sup_esq", NBR)
    e.pilar = calc.Pilar("P", 80.0, 20.0, posicao="canto_sup_esq")
    e.furos = [geo.Furo(97.5, -52.5, 105.0, 115.0)]
    r = calc.calcular(e)
    assert r.c1.u == 0.0
    texto = relatorio_texto.relatorio(r)        # não pode levantar IndexError
    assert "Superfície C'" in texto and "Ruptura!" in texto


# ---------------------------------------------------------------- revisão da fase 2


def test_ke_limitado_e_nota_e_nao_alerta():
    """ux-8: a nota aparecia como alerta amarelo em toda laje com d < 20 cm."""
    r = calc.calcular(entrada_exemplo("interno", NBR))
    assert r.ke_bruto > 2.0
    assert r.notas == ["Coeficiente de escala ke limitado a 2 (19.5.3.2)."]
    assert not any("ke" in a for a in r.alertas)
    r = calc.calcular(entrada_exemplo("interno", NBR, h=25.0, dx=20.0))
    assert r.ke_bruto == pytest.approx(2.0) and r.notas == []


def test_mensagens_com_limites_arredondados_e_primos_tipograficos():
    """ux-12: 0,5d e 0,75d com 2 casas; C′ e C″ como na tabela, e não C' e C''."""
    e = entrada_exemplo("interno", NBR.com(so=8.0, sr=11.0), dx=15.0625, dy=13.8125)
    r = calc.calcular(e)
    assert r.d == pytest.approx(14.4375)
    assert "so = 8 cm excede 0,5d = 7,22 cm (Fig. 19.9)." in r.erros
    assert "sr = 11 cm excede 0,75d = 10,83 cm (19.5.3.3)." in r.erros
    r = calc.calcular(entrada_exemplo("canto_sup_esq", NBR.com(max_linhas=3)))
    assert "Com 3 linhas o contorno C″ ainda exige armadura." in r.erros
    assert any(a.startswith("τSd em C′ = ") for a in r.alertas)
    for texto in r.erros + r.alertas + r.notas:
        assert "C'" not in texto, texto


def test_espacamentos_tem_piso_de_1_cm():
    """rob-4: com d < 4/3 cm, sr = 0 dividia τRd3 por zero."""
    so, sr, erros = calc.espacamentos(1.0, NBR)
    assert (so, sr) == (1.0, 1.0) and len(erros) == 2
    assert calc.espacamentos(15.0, NBR) == (7.0, 11.0, [])
    assert calc.espacamentos(15.0, NBR.com(so=-2.0, sr=0.0)) == (7.0, 11.0, [])
    r = calc.calcular(entrada_exemplo("interno", NBR, h=2.0, dx=1.0))
    assert not r.armadura.ok and not r.ok


@pytest.mark.parametrize("obrigatoria", [False, True])
def test_fywd_nulo_reprova_sem_excecao(obrigatoria):
    """rob-5: fywd = 0 dava ZeroDivisionError (armadura obrigatória) ou 1000 barras mudas."""
    crit = NBR.com(fywd_estribo=(0.0, 0.0), armadura_obrigatoria=obrigatoria)
    r = calc.calcular(entrada_exemplo("interno", crit))
    a = r.armadura
    assert not a.ok and not r.ok and len(a.iteracoes) == 1
    assert ("fywd nulo ou negativo nos critérios: a armadura de punção não resiste "
            "(19.5.3.3).") in r.erros


def test_sem_solucao_em_1000_barras_explica_o_motivo():
    e = entrada_exemplo("interno", NBR)
    e.carregamentos = [calc.Carregamento("C1", fk=2000.0)]
    e.armadura = calc.ArmaduraPuncao(pm.ESTRIBO, 5.0)
    r = calc.calcular(e)
    a = r.armadura
    assert a.n == 1000 and not a.ok and not r.ok
    assert any(m.startswith("Nem 1000 barras Ø5 por contorno atingem τRd3 ≥ τSd em C′")
               for m in r.erros), r.erros
    e.armadura = calc.ArmaduraPuncao(pm.STUD, 5.0)
    assert any(m.startswith("Nem 1000 conectores Ø5") for m in calc.calcular(e).erros)


@pytest.mark.parametrize("campo, valor", [
    ("fywd_estribo", (0.0, 435.0)), ("fywd_estribo", (250.0, 0.0)), ("fywd_stud", (0.0, 0.0)),
    ("fywd_stud", (-1.0, 435.0)), ("h_fywd", (15.0, 15.0)), ("h_fywd", (-1.0, 35.0)),
    ("linhas_minimas", 51), ("linhas_minimas", 2 ** 60), ("linhas_minimas", 1e308),
    ("max_linhas", 201), ("max_linhas", 0), ("kn_por_tf", 9.0), ("kn_por_tf", 1.0),
    ("kn_por_tf", 9.81), ("gama_f", 10 ** 400), ("fyk", 10 ** 400), ("so", 10 ** 400),
    ("fywd_estribo", (10 ** 400, 435.0))])
def test_saneado_devolve_o_padrao_fora_da_faixa(campo, valor):
    """rob-5, rob-6, rob-8 e rob-10: valores que dividiam por zero, travavam o cálculo, mudavam
    em silêncio na página Critérios ou levantavam OverflowError."""
    crit = NBR.com(**{campo: valor}).saneado()
    assert getattr(crit, campo) == getattr(NBR, campo)


@pytest.mark.parametrize("campo, valor", [
    ("linhas_minimas", 50), ("max_linhas", 200), ("kn_por_tf", 9.80665), ("kn_por_tf", 10),
    ("h_fywd", (0.0, 35.0)), ("fywd_stud", (280.0, 435.0)), ("linhas_minimas", 0)])
def test_saneado_mantem_os_valores_validos(campo, valor):
    crit = NBR.com(**{campo: valor}).saneado()
    assert getattr(crit, campo) == valor


def test_conjunto_alternativo_nao_desconta_aberturas_na_excentricidade():
    """eng-5 e ux-7: no conjunto alternativo a opção vem desmarcada."""
    assert not pm.CRITERIOS_ALTERNATIVO.furos_na_excentricidade
    assert pm.CRITERIOS_NBR.furos_na_excentricidade
    assert "aberturas em e* e Wp" in pm.diferencas(pm.CRITERIOS_NBR, pm.CRITERIOS_ALTERNATIVO)


def test_relatorio_texto_usa_o_caso_que_governa_e_o_eixo_do_wp():
    """eng-9: 'Dados Iniciais' mostrava o caso de maior Fd, e não o que governa C′."""
    from estructo.puncao.calcpunc import relatorio_texto
    e = entrada_exemplo("borda_superior", NBR.com(wp_no_centroide=False))
    e.carregamentos = [calc.Carregamento("C1", 8.0, 7.0, 5.0), calc.Carregamento("C2", 9.0)]
    r = calc.calcular(e)
    assert r.c1.esforco == "C1"
    linhas = relatorio_texto.relatorio(r).splitlines()
    assert "Fd (tf): 11.2" in linhas and "Mxd (tf.m): 9.8" in linhas and "Myd (tf.m): 7" in linhas
    assert "Módulo plástico (Wp) calculado pelo centróide do pilar." in linhas
    e.criterios = NBR
    linhas = relatorio_texto.relatorio(calc.calcular(e)).splitlines()
    assert "Módulo plástico (Wp) calculado pelo centróide do perímetro crítico." in linhas
