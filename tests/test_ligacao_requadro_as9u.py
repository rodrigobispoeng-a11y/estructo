"""AS.9u2: a ligação do contorno dos vãos da cobertura (cantoneira parafusada nas almas, D-4040) e o que as folhas do piso dizem da do requadro.

Oráculos à mão, com Ue 200 × 75 × 25 × 2,65 (raio externo 5,3 mm, CF-26: fy 260, fu 400), parafuso A307 de 12,7 mm, chapa A36 (fy 250, fu 400) de 4,75 mm e as
fórmulas da NBR 14762:2010 (10.3) e da NBR 8800:2024. Edifício: o galpão de `test_aberturas_cobertura_as9d`.
"""
import dataclasses
import math
from types import SimpleNamespace

import numpy as np
import pytest

from estructo.aco import ligacao_requadro as lr
from estructo.aco import ligacoes_do_requadro as lq
from estructo.aco import relatorio as ra
from estructo.aco import verificacao_edificio as ve
from estructo.aco.barras import NaoPrevisto
from estructo.aco.materiais import aco
from estructo.aco.secoes import secao
from estructo.aco.torcao_do_requadro import DosVaos
from estructo.analitico import combinacoes as cm
from estructo.modelo import aberturas_piso as ap
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import conjuntos_metalicos as cj
from estructo.modelo import ligacoes_projeto as lgp
from tests.test_aberturas_cobertura_as9d import VAO, _cantos, _com_vao, _das
from tests.test_laje_steel_deck_as9f import _portico_carregado

UE, D, BORDA = "Ue 200 × 75 × 25 × 2,65", 0.0127, 0.040
CF26 = aco("NBR 6649/6650 CF-26")


def _cantoneira(aberto=True, t=0.00475, peca=UE, apoio=UE):
    return lr.cantoneira(secao(peca), secao(apoio), aberto, D, BORDA, aco("ASTM A36"), t)


def _conta(c, n, l, v):  # noqa: E741
    return lr.verificar(c, secao(UE), CF26, secao(UE), CF26, D, "ASTM A307", BORDA, [n], [l], [v], ["ELU1"])


# --- a cantoneira ---------------------------------------------------------------------------------------------------
def test_medidas_da_cantoneira():
    """Lado aberto: a altura entre os enrijecedores é 200 − 2 × 25 − 2 × 5 = 140 mm, que dá 80 mm entre furos e 30 de borda; a excentricidade, a mesa além da alma, a folga e a
    borda da peça: 72,35 + 10 + 40 = 122,35 mm. Nas costas da alma, 50 mm."""
    c = _cantoneira()
    assert (c.altura, c.entre, c.borda, c.excentricidade) == pytest.approx((0.140, 0.080, 0.030, 0.12235))
    assert (c.aba_da_peca, c.aba_do_apoio) == pytest.approx((0.15235, 0.070)) and c.medidas == "152 × 70 × 140 × 4,75"
    assert _cantoneira(aberto=False).excentricidade == pytest.approx(0.050)


def test_no_perfil_baixo_a_borda_diminui_e_o_que_nao_cabe_e_recusado():
    """Ue 150 com enrijecedor de 20: 150 − 40 − 10 = 100 mm; com 30 de borda sobram 40 mm entre furos, mais que 2·d + 14,2 = 39,6. No Ue 100 com 17, 56 mm não bastam."""
    c = _cantoneira(peca="Ue 150 × 60 × 20 × 2,65", apoio="Ue 150 × 60 × 20 × 2,65")
    assert (c.entre, c.borda) == pytest.approx((0.040, 0.030))
    with pytest.raises(NaoPrevisto, match="não cabem"):
        _cantoneira(peca="Ue 100 × 50 × 17 × 2,65", apoio="Ue 100 × 50 × 17 × 2,65")


def test_todas_as_verificacoes_a_mao():
    """V = 5 kN, L = 0,2 kN e N = 0,4 kN, do lado aberto."""
    r = _conta(_cantoneira(), 0.4, 0.2, 5.0)
    fv, ft = 0.4 * 126.677 * 415 / 1.35 / 1000, 0.75 * 126.677 * 415 / 1.35 / 1000           # 15,58 e 29,21 kN
    na_peca = math.hypot(2.5, 0.2 + 5 * 122.35 / 80)                                          # 8,235 kN
    no_apoio = math.hypot(2.5, 0.1 + 5 * 40 / 80)                                             # 3,607 kN
    puxa = (0.4 * 70 / 30 + 0.2 * 122.35 / 30) / 2                                            # 0,8745 kN
    assert r[lr.NA_PECA].aproveitamento == pytest.approx((na_peca / fv) ** 2 + (0.1 / ft) ** 2, rel=1e-4)
    assert r[lr.NO_APOIO].aproveitamento == pytest.approx((no_apoio / fv) ** 2 + (puxa / ft) ** 2, rel=1e-4)
    furo = (0.183 * 2.65 + 1.53) * 12.7 * 2.65 * 400 / 1.55 / 1000                            # 17,50 kN; o rasgamento dá 29,2
    assert (r[lr.FURO_DA_PECA].solicitante, r[lr.FURO_DA_PECA].resistente) == pytest.approx((na_peca, furo), rel=1e-4)
    assert (r[lr.FURO_DO_APOIO].solicitante, r[lr.FURO_DO_APOIO].resistente) == pytest.approx((no_apoio, furo), rel=1e-4)
    # aba da peça: W líquido 11.951 mm³ (furos de 16,2 mm a ±40), Mrd = 2,716 kN·m; Nrd = 29,81 kN com K = 2,1 e χ = 0,1972
    assert r[lr.ABA_DA_PECA].aproveitamento == pytest.approx(0.4 / 29.806 + 5 * 0.12235 / 2.71611, rel=1e-3)
    # aba do apoio na linha de furos: Mrd fora do plano = 107,6 × 4,75²/4 × 250/1,1 = 0,13794 kN·m
    assert r[lr.ABA_DO_APOIO].aproveitamento == pytest.approx(5 * 0.040 / 2.71611 + (0.4 * 0.040 + 0.2 * 0.12235) / 0.137939, rel=1e-3)
    assert r[lr.BLOCO].resistente == pytest.approx((0.6 * 250 * 522.5 + 400 * 104.025) / 1350, rel=1e-4)
    # alma: o parafuso puxa a 189,4/2 − 40 = 54,7 mm da mesa e dobra uma faixa de 2 × 54,7 + 12,7 = 122,1 mm
    assert r[lr.ALMA].solicitante == pytest.approx(puxa, rel=1e-4)
    assert r[lr.ALMA].resistente == pytest.approx(122.1 * 2.65 ** 2 / 4 * 260 / 1.1 / 54.7 / 1000, rel=1e-4)
    # furos da cantoneira com a força da peça: αe = 0,183 × 4,75 + 1,53; o rasgamento, com 30 mm de borda, dá 39,3 kN. Cortante: seção bruta 90,7 kN
    assert (r[lr.FURO_DA_ABA].solicitante, r[lr.FURO_DA_ABA].resistente) == pytest.approx((na_peca, 2.39925 * 12.7 * 4.75 * 400 / 1.55 / 1000), rel=1e-4)
    assert (r[lr.CORTANTE].solicitante, r[lr.CORTANTE].resistente) == pytest.approx((math.hypot(5, 0.4), 0.6 * 140 * 4.75 * 250 / 1100), rel=1e-4)


def test_so_com_forca_de_lado_governa_a_flexao_na_dobra():
    """L = 1 kN: 0,12235 kN·m na dobra, com Mrd = 140 × 4,75²/4 × 250/1,1 = 0,17947 kN·m."""
    assert _conta(_cantoneira(), 0.0, 1.0, 0.0)[lr.ABA_DA_PECA].aproveitamento == pytest.approx(0.12235 / 0.179475, rel=1e-4)


def test_com_perfil_grosso_os_furos_vao_pela_nbr_8800():
    """Peça, apoio e chapa de 6,3 mm: a parte mais fina passa de 4,75 mm e vale a NBR 8800:
    1,2 × (30 − 7,1) × 6,3 × 400/1,35 = 51,3 kN e 2,4 × 12,7 × 6,3 × 400/1,35 = 56,9 kN."""
    grosso = dataclasses.replace(secao(UE), tw=0.0063, tf=0.0063, raio=0.0126)
    c = _cantoneira(t=0.0063)
    r = lr.verificar(c, grosso, CF26, grosso, CF26, D, "ASTM A307", BORDA, [0.0], [0.0], [5.0], ["ELU1"])
    assert r[lr.FURO_DA_ABA].resistente == pytest.approx(1.2 * 22.9 * 6.3 * 400 / 1350, rel=1e-4)


def test_perfis_de_alturas_diferentes_com_o_topo_alinhado():
    """Ue 150 em Ue 200, 25 mm acima do eixo: na alma do apoio cabem de −70 a 70 mm, na da peça de 25 − 69,7 a 25 + 69,7. Em comum, de −44,7 a 70: 114,7 mm, com 50 entre
    furos (30 de borda) e o meio a 12,65 mm do eixo do apoio e 12,35 do da peça."""
    c = lr.cantoneira(secao("Ue 150 × 60 × 20 × 2,65"), secao(UE), True, D, BORDA, aco("ASTM A36"), 0.00475, 0.025)
    assert (c.entre, c.altura, c.fora_do_apoio, c.fora_da_peca) == pytest.approx((0.050, 0.110, 0.01265, 0.01235), abs=1e-6)
    r = _conta(c, 0.4, 0.0, 0.0)
    assert r[lr.FURO_DA_PECA].solicitante == pytest.approx(0.2 + 0.4 * 12.35 / 50, rel=1e-4)
    # alma: os parafusos ficam a 57,05 e 82,35 mm das mesas; o de longe dobra mais: 82,35 × (1 − 25,3/189,4) = 71,35 numa faixa de 177,4
    a, b = (57.05 * (1 + 25.3 / 189.4)) / (2 * 57.05 + 12.7), (82.35 * (1 - 25.3 / 189.4)) / (2 * 82.35 + 12.7)
    assert r[lr.ALMA].resistente == pytest.approx(2.65 ** 2 / 4 * 260 / 1.1 / 1000 / max(a, b), rel=1e-4)


def test_o_sinal_da_forca_nao_muda_a_conta():
    a, b = _conta(_cantoneira(), 0.4, 0.2, 5.0), _conta(_cantoneira(), -0.4, -0.2, -5.0)
    assert {k: x.aproveitamento for k, x in a.items()} == {k: x.aproveitamento for k, x in b.items()}


# --- no edifício ----------------------------------------------------------------------------------------------------
def _verificador(p, e):
    s = _portico_carregado(p, e)
    return ve.Verificador(p, e, (s, cm.resolver_casos(s)))


@pytest.fixture(scope="module")
def obra():
    p, e, t, c = _com_vao(VAO)
    v = _verificador(p, e)
    return p, e, t, c, v, v.resultado()


def test_cada_ponta_tem_a_sua_ligacao(obra):
    """Quatro pontas de barrote nas terças, quatro de travessa e duas da terça cortada, de x = 3 m, nos barrotes."""
    _p, e, _t, c, v, r = obra
    achados = [q for _p, _a, q in lq._Leitor(v).encontros()]
    b = {x.nome.split("-")[-1]: x.id for x in _das(e, c).values()}
    por = [(q.peca.id, q.apoio.id) for q in achados]
    assert len(por) == len(set(por)) == 10
    assert sorted(i for i, _a in por if i in b.values()) == sorted([*b.values()] * 2)
    assert {a for i, a in por if i not in (b["B1"], b["B2"])} == {b["B1"], b["B2"]}
    assert sum(x.quantos for x in r.ligacoes) == 10 and all(x.ok for x in r.ligacoes) and not r.ligacoes_a_ver


def test_a_forca_e_a_reacao_da_travessa(obra):
    """Travessa de 2 m com 0,1759 de permanente, 0,3125 de variável e 1.013,7 mm² de aço a 78,5 kN/m³ (0,0796 kN/m), biapoiada:
    1,5 × 0,4884 + 1,25 × 0,0796 = 0,8320 kN em cada ponta, repartidos pela água de 10 % na altura e na largura da seção."""
    _p, _e, _t, _c, v, _r = obra
    achadas = [q for _p, _a, q in lq._Leitor(v).encontros() if q.peca.nome.endswith(("T1", "T2"))]
    total = 1.5 * (0.175873 + 0.3125) + 1.25 * 1013.7e-6 * 78.5
    assert len(achadas) == 4
    for q in achadas:
        n, l, h = np.abs(q.forcas[0])  # noqa: E741
        assert (l, h) == pytest.approx((total * 0.1 / math.sqrt(1.01), total / math.sqrt(1.01)), rel=5e-3) and n < 0.01


def test_o_lado_aberto_do_apoio_e_o_do_desenho(obra):
    """A alma do U está em −b/2 na largura da seção (`perfis_metalicos.contorno`): a peça que vai para lá chega pelas costas."""
    _p, _e, _t, _c, v, _r = obra
    lados = []
    for _p, _a, q in lq._Leitor(v).encontros():
        largura = np.array(bm.eixos_locais(q.apoio.inicio, q.apoio.fim, q.apoio.angulo)[1])
        meio = (np.array(q.peca.inicio) + q.peca.fim) / 2
        na_reta = np.array(q.apoio.inicio)
        assert q.aberto is bool((meio - na_reta) @ largura > 0)
        lados.append(q.aberto)
    assert True in lados and False in lados


@pytest.mark.parametrize("vezes, segura", [(13, False), (0.5, True)])
def test_a_chapa_engrossa_quando_precisa(obra, vezes, segura):
    """Com 13 vezes a força a chapa de 4,75 mm não passa: a escolhida é a menor em que todas passam ou a que chega mais perto."""
    _p, _e, _t, _c, v, _r = obra
    torcao = DosVaos(v)
    torcao.seguram.clear()
    lista = [(q, dataclasses.replace(q, forcas=q.forcas * vezes)) for _p, _a, q in torcao.encontros]
    for d in (torcao._no_apoio, torcao._da_peca):
        for chave, qs in d.items():
            d[chave] = [novo for q in qs for velho, novo in lista if velho is q]
    r = lq.do_grupo("AC1", [(q.peca, q) for _v, q in lista], torcao)
    assert bool(torcao.seguram) is segura
    piores = [max(x.aproveitamento for _v, q in lista for x in torcao.leitor.verificar(q, t, torcao.na_ponta(q), torcao.torque(q) if segura else None)[1].values())
              for t in lq.ESPESSURAS]
    escolhida = next((t for t, u in zip(lq.ESPESSURAS, piores) if u <= 1), lq.ESPESSURAS[int(np.argmin(piores))])
    assert (piores[0] > 1) is not segura and all(x.perfil.endswith(f"{1000 * escolhida:g} mm".replace(".", ",")) for x in r)


def test_lado_no_portico_fica_para_o_apoio_da_terca():
    """Com o vão encostado no pórtico de y = 5 m só há um barrote: duas pontas dele, uma de cada travessa e a da terça cortada."""
    p, e, _t, _c = _com_vao(_cantos(2.0, 4.0, 5.0, 8.5))
    assert sum(x.quantos for x in _verificador(p, e).resultado().ligacoes) == 5


def test_perfil_que_nao_e_dobrado_sai_sem_verificacao():
    p, e, _t, _c = _com_vao(VAO, pecas=cj.OUTRAS, perfil_barrote="W 200 × 15,0")
    r = _verificador(p, e).resultado()
    assert r.ligacoes_a_ver and all(lq.SO_DOBRADOS == x.motivo and not x.ok for x in r.ligacoes_a_ver)
    assert "com pendência" in ra.mensagem(r)
    assert any(a.codigo == ra.NAO_VERIFICADO and "só é calculada" in a.mensagem for a in ra.avisos_dos_perfis(p, e, r))


def test_os_recusados_ficam_no_nome_da_abertura():
    p, e, _t, c = _com_vao(VAO, pecas=cj.OUTRAS, perfil_barrote="W 200 × 15,0")
    assert {x.nome for x in _verificador(p, e).resultado().ligacoes} == {f"Ligações de {c.nome}"}


def test_com_desnivel_as_iguais_saem_numa_linha_so():
    p, e, _t, _c = _com_vao(VAO, pecas=cj.OUTRAS, perfil="Ue 150 × 60 × 20 × 2,65", perfil_barrote="Ue 150 × 60 × 20 × 2,65")
    r = _verificador(p, e).resultado().ligacoes
    linhas = [(x.perfil, "das mesas" in x.avisos[0]) for x in r]
    assert sum(x.quantos for x in r) == 10 and len(linhas) == len(set(linhas))


def test_ponta_engastada_nao_tem_ligacao_calculada():
    p, e, _t, c = _com_vao(VAO)
    b = _das(e, c)["B1"]
    b.articulada_inicio = b.articulada_fim = False
    r = _verificador(p, e).resultado()
    assert [x for x in r.ligacoes if "momento" in x.motivo and x.e_de(b.id)]


def test_travessa_perto_da_terca_sobrepoe_as_cantoneiras():
    """Travessa a 12 cm da terça: a aba do barrote vai a 152,35 − 37,5 = 115 mm do nó, e a alma da travessa pode estar a 120 − 37,5 = 82 mm."""
    p, e, _t, _c = _com_vao(_cantos(1.62, 4.0, 6.5, 8.5))
    r = _verificador(p, e).resultado()
    assert sum(x.quantos for x in r.ligacoes if x.motivo == lq.SOBREPOSTAS) == 4 and sum(x.quantos for x in r.ligacoes) == 10


def test_no_relatorio(obra):
    p, e, _t, c, _v, r = obra
    ctx = SimpleNamespace(projeto=p, edificio=e, resultado=SimpleNamespace(metalicas=r))
    pagina = ra.pagina(ctx)
    assert "Ligações dos vãos da cobertura" in pagina and "152 × 70 × 140 × 4,75 mm" in pagina and "ligações dos vãos da cobertura atendem" in ra.mensagem(r)
    b1 = _das(e, c)["B1"]
    da_peca = ra.pagina_do_elemento(ctx, b1.id)
    assert "Cantoneira de chapa dobrada" in da_peca and "iguais" in da_peca
    assert r.por_elemento()[b1.id] == next(x.aproveitamento for x in r.perfis if x.elemento_id == b1.id)


# --- o requadro do piso ---------------------------------------------------------------------------------------------
def test_as_folhas_do_piso_dizem_o_que_falta_ligar():
    barras = [bm.BarraMetalica(n, inicio=(0.0, k, 3.0), fim=(3.0, k, 3.0), perfil="W 200 × 15,0", funcao=bm.REQUADRO) for k, n in enumerate(("B1", "B2"))]
    x = lgp.LigacaoDeProjeto("LG4", lgp.NOS[0], [lgp.LugarDaLigacao((b.id, v), (0.0, 0.0, 0.0)) for b in barras for v in ("v1", "v2")], {"tipo": "x"}, lgp.DIGITADOS)
    e, ids = SimpleNamespace(barras_metalicas=barras, ligacoes_projeto=[x]), [b.id for b in barras]
    assert ap.da_ligacao(e, ["outra"]).startswith("A ligação das barras calcula-se")
    assert ap.da_ligacao(e, ids) == "Falta dimensionar a ligação de B1, B2 (Ligações do projeto)."
    x.resultado = {"ok": True, "assinatura": lgp.assinatura(x.entrada)}
    assert ap.da_ligacao(e, ids) == "Ligação das barras: LG4 (Ligações do projeto)."
    x.origem = lgp.DE_EXEMPLO
    assert "B1, B2" in ap.da_ligacao(e, ids)
    x.origem = lgp.DO_PORTICO
    x.lugares.pop()                                                                          # B2 fica com uma ponta só
    assert ap.da_ligacao(e, ids) == "Falta dimensionar a ligação de B2 (Ligações do projeto)."
    x.entrada["tipo"] = "y"                                                                  # mudou depois da conta
    assert "B1, B2" in ap.da_ligacao(e, ids)
