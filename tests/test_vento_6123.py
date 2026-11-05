"""C.12.1: vento pela NBR 6123:1988 (edição 2023 a conferir, DUVIDAS D-10).

Oráculos: cálculo manual passo a passo nos comentários de cada teste, com os parâmetros da
tabela 1 e da tabela 3 transcritos abaixo (conferência humana pendente, DUVIDAS D-10). As
potências foram feitas por logaritmo natural: a^p = exp(p · ln a), com 7 casas.
"""
import json
import math

import pytest

from estructo.cargas.vento import fatores, forcas_arrasto, vento_por_pavimento
from estructo.modelo import (
    AVISO, ERRO, DirecaoVento, Edificio, Obra, Pavimento, Projeto, Vento, cota_terreno_vento, validar,
)
from estructo.modelo.arquivo_provisorio import (
    FORMATO, ArquivoInvalido, abrir, de_dicionario, para_dicionario, salvar,
)
from estructo.normas.vento_6123 import (
    CASO_S1_PLANO, CASO_S1_USUARIO, CASO_S1_VALE, TABELA_1, VentoInvalido, classe_por_dimensao,
    fator_s1, fator_s2, fator_s3, forca_arrasto, pressao_dinamica, velocidade_caracteristica,
)
from estructo.unidades import de_interna

# --- transcrição das tabelas (o que o agente transcreveu; conferir, DUVIDAS D-10) ------------

# Tabela 1 da NBR 6123:1988: categoria → zg (m) e (b, p) para as classes A, B, C.
# Fr (categoria II) = 1,00 / 0,98 / 0,95 para A / B / C.
TABELA_1_TRANSCRITA = {
    "I": (250, ((1.10, 0.06), (1.11, 0.065), (1.12, 0.07))),
    "II": (300, ((1.00, 0.085), (1.00, 0.09), (1.00, 0.10))),
    "III": (350, ((0.94, 0.10), (0.94, 0.105), (0.93, 0.115))),
    "IV": (420, ((0.86, 0.12), (0.85, 0.125), (0.84, 0.135))),
    "V": (500, ((0.74, 0.15), (0.73, 0.16), (0.71, 0.175))),
}
FR_TRANSCRITO = {"A": 1.00, "B": 0.98, "C": 0.95}


def test_tabela_1_transcrita():
    assert len(TABELA_1) == 15
    for cat, (zg, linhas) in TABELA_1_TRANSCRITA.items():
        for classe, (b, p) in zip("ABC", linhas):
            par = TABELA_1[(cat, classe)]
            assert (par.b, par.p, par.zg) == (b, p, zg), (cat, classe)
            # 5.3.3: o fator de rajada é sempre o da categoria II, qualquer que seja a categoria
            assert par.fr == FR_TRANSCRITO[classe]


def test_tabela_3_transcrita():
    assert [fator_s3(g) for g in (1, 2, 3, 4, 5)] == [1.10, 1.00, 0.95, 0.88, 0.83]
    for invalido in (0, 6, True, "2", None):
        with pytest.raises(VentoInvalido):
            fator_s3(invalido)


# --- fatores isolados ------------------------------------------------------------------------

def test_s2_categoria_iv_classe_b_a_30_m():
    # Oráculo manual. Categoria IV, classe B: b = 0,85, p = 0,125; Fr (cat. II, classe B) = 0,98.
    #   z/10 = 30/10 = 3,0
    #   ln 3,0 = 1,0986123;  0,125 × 1,0986123 = 0,1373265;  exp(0,1373265) = 1,1472027
    #   S2 = 0,85 × 0,98 × 1,1472027 = 0,833 × 1,1472027 = 0,9556198
    # (Observação: o pedido citava b = 0,86, que é o da classe A da categoria IV; para a
    # classe B a transcrição dá 0,85. Ver DUVIDAS D-10.)
    assert fator_s2(30.0, "IV", "B") == pytest.approx(0.9556198, rel=1e-6)


def test_vk_e_q_com_v0_40_categoria_iv_classe_b_a_30_m():
    # Continuação do oráculo acima: V0 = 40 m/s, S1 = 1,0 (5.2 a), S3 = 1,00 (grupo 2).
    #   Vk = 40 × 1,0 × 0,9556198 × 1,00 = 38,22479 m/s
    #   Vk² = 1461,1349;  q = 0,613 × 1461,1349 = 895,676 N/m² = 0,895676 kPa
    s2 = fator_s2(30.0, "IV", "B")
    vk = velocidade_caracteristica(40.0, fator_s1(CASO_S1_PLANO), s2, fator_s3(2))
    assert vk == pytest.approx(38.22479, rel=1e-6)
    assert pressao_dinamica(vk) == pytest.approx(0.895676, rel=1e-5)


def test_vale_protegido_e_grupo_1_categoria_ii_classe_a_a_10_m():
    # Oráculo manual com números redondos. Categoria II, classe A: b = 1,00, Fr = 1,00, p = 0,085.
    #   z = 10 m: (10/10)^0,085 = 1  →  S2 = 1,00 × 1,00 × 1 = 1,000
    #   S1 = 0,9 (vale protegido, 5.2 c); S3 = 1,10 (grupo 1, tabela 3); V0 = 35 m/s
    #   Vk = 35 × 0,9 × 1,000 × 1,10 = 34,65 m/s
    #   q = 0,613 × 34,65² = 0,613 × 1200,6225 = 735,9816 N/m² = 0,7359816 kPa
    s2 = fator_s2(10.0, "II", "A")
    assert s2 == pytest.approx(1.0, abs=1e-12)
    vk = velocidade_caracteristica(35.0, fator_s1(CASO_S1_VALE), s2, fator_s3(1))
    assert vk == pytest.approx(34.65, rel=1e-12)
    assert pressao_dinamica(vk) == pytest.approx(0.7359816, rel=1e-6)


def test_s2_abaixo_de_5_m_usa_5_m():
    # HIPÓTESE CONSERVADORA (DUVIDAS D-11): z < 5 m usa z = 5 m.
    # Categoria V, classe C: b = 0,71, Fr = 0,95, p = 0,175.
    #   (5/10) = 0,5;  ln 0,5 = −0,6931472;  0,175 × (−0,6931472) = −0,1213008
    #   exp(−0,1213008) = 0,8857675;  S2 = 0,71 × 0,95 × 0,8857675 = 0,6745 × 0,8857675 = 0,5974502
    for z in (0.0, 3.0, 5.0):
        assert fator_s2(z, "V", "C") == pytest.approx(0.5974502, rel=1e-6)
    assert fator_s2(5.5, "V", "C") > fator_s2(5.0, "V", "C")


def test_s2_acima_da_altura_gradiente_e_erro():
    assert fator_s2(250.0, "I", "A") > 0          # no limite ainda vale
    with pytest.raises(VentoInvalido, match="gradiente"):
        fator_s2(250.5, "I", "A")
    for z in (-0.1, math.nan, math.inf, None):
        with pytest.raises(VentoInvalido):
            fator_s2(z, "II", "A")
    for cat, cls in (("VI", "A"), ("II", "D"), ("", ""), (None, "A")):
        with pytest.raises(VentoInvalido):
            fator_s2(10.0, cat, cls)


def test_classe_pela_maior_dimensao():
    # 5.3.2: A até 20 m; B acima de 20 m até 50 m; C acima de 50 m.
    assert [classe_por_dimensao(d) for d in (5.0, 20.0, 20.01, 50.0, 50.01, 120.0)] == list("AABBCC")
    for d in (0.0, -1.0, math.nan):
        with pytest.raises(VentoInvalido):
            classe_por_dimensao(d)


def test_s1_casos():
    assert fator_s1(CASO_S1_PLANO) == 1.0
    assert fator_s1(CASO_S1_VALE) == 0.9
    assert fator_s1(CASO_S1_USUARIO, 1.23) == 1.23
    for ruim in (None, 0.0, -1.0, math.nan):
        with pytest.raises(VentoInvalido):
            fator_s1(CASO_S1_USUARIO, ruim)
    with pytest.raises(VentoInvalido):
        fator_s1("montanha")


def test_pressao_dinamica_unidades():
    # Teste dimensional (ADR-0001): Vk = 10 m/s → q = 0,613 × 100 = 61,3 N/m² = 0,0613 kPa.
    assert pressao_dinamica(10.0) == pytest.approx(0.0613, rel=1e-12)
    # Vk = 40 m/s → 0,613 × 1600 = 980,8 N/m² = 0,9808 kPa;
    # em tf/m²: 0,9808 / 9,80665 = 0,1000138 tf/m² (≈ 100 kgf/m²).
    q = pressao_dinamica(40.0)
    assert q == pytest.approx(0.9808, rel=1e-12)
    assert de_interna(q, "pressao", "tf/m²") == pytest.approx(0.1000138, rel=1e-6)
    assert de_interna(q, "pressao", "kN/m²") == pytest.approx(0.9808, rel=1e-12)


def test_forca_de_arrasto_isolada():
    # Fa = Ca·q·Ae = 1,2 × 0,9808 kPa × 30 m² = 35,3088 kN
    assert forca_arrasto(1.2, 0.9808, 30.0) == pytest.approx(35.3088, rel=1e-12)
    with pytest.raises(VentoInvalido):
        forca_arrasto(-1.0, 1.0, 1.0)


# --- edifício --------------------------------------------------------------------------------

def edificio_exemplo(**vento) -> Edificio:
    """Fundação e Térreo na cota 100,00; Tipo 103,00 com 3 repetições (103, 106, 109);
    Cobertura 112,00. Vento: V0 = 40 m/s, plano, categoria II, classe A, grupo 2."""
    dados = dict(v0=40.0, caso_s1=CASO_S1_PLANO, categoria="II", classe="A", grupo_s3=2,
                 origens={"v0": "isopleta, Manaus (exemplo de teste)"},
                 direcoes=[DirecaoVento("X+", 0.0, 1.30, 20.0, {"ca": "usuário (teste)"}),
                           DirecaoVento("Y+", math.pi / 2, 1.10, 12.0, {"ca": "usuário (teste)"})])
    dados.update(vento)
    return Edificio("Torre", pavimentos=[
        Pavimento("Fundação", 100.0, 0.0, "Fundação"),
        Pavimento("Térreo", 100.0, 3.0, "Térreo"),
        Pavimento("Tipo", 103.0, 3.0, "Tipo", repeticoes=3),
        Pavimento("Cobertura", 112.0, 3.0, "Cobertura"),
    ], vento=Vento(**dados))


def projeto_com(edificio: Edificio) -> Projeto:
    return Projeto(obra=Obra(nome="Obra", autores=["Eng. Rodrigo"]), edificios=[edificio])


# Oráculo manual da categoria II, classe A (b = 1,00, Fr = 1,00, p = 0,085), V0 = 40 m/s,
# S1 = 1,0, S3 = 1,00. S2 = (z/10)^0,085 = exp(0,085 · ln(z/10)); Vk = 40·S2; q = 0,613·Vk².
#   z (m)  ln(z/10)    0,085·ln    S2         Vk (m/s)   Vk²         q (N/m²)
#   5      −0,6931472  −0,0589175  0,9427845  37,71138   1422,1483   871,7769
#   6      −0,5108256  −0,0434202  0,9575090  38,30036   1466,9175   899,2204
#   7,5    −0,2876821  −0,0244530  0,9758436  39,03374   1523,6331   933,9871
#   9      −0,1053605  −0,0089556  0,9910843  39,64337   1571,5971   963,3890
#   10,5   +0,0487902  +0,0041472  1,0041558  40,16623   1613,3261   988,9689
#   12     +0,1823216  +0,0154973  1,0156180  40,62472   1650,3680   1011,6756
# z = 0 e z = 3 m usam z = 5 m (HIPÓTESE CONSERVADORA, D-11).
S2_ORACULO = {5: 0.9427845, 6: 0.9575090, 7.5: 0.9758436, 9: 0.9910843, 10.5: 1.0041558, 12: 1.0156180}
VK_ORACULO = {5: 37.71138, 6: 38.30036, 7.5: 39.03374, 9: 39.64337, 10.5: 40.16623, 12: 40.62472}
Q_ORACULO = {5: 0.8717769, 6: 0.8992204, 7.5: 0.9339871, 9: 0.9633890, 10.5: 0.9889689, 12: 1.0116756}  # kPa


def test_terreno_padrao_e_a_fundacao():
    e = edificio_exemplo()
    cota, texto = cota_terreno_vento(e)
    assert cota == 100.0 and "D-09" in texto
    e.vento.cota_terreno = 98.5
    e.vento.origens["cota_terreno"] = "levantamento topográfico"
    assert cota_terreno_vento(e) == (98.5, "levantamento topográfico")


def test_terreno_sem_fundacao_e_o_menor_nivel():
    e = edificio_exemplo()
    e.pavimentos = e.pavimentos[1:]
    e.pavimentos[0].cota = 97.0      # Térreo rebaixado: o menor nível manda
    e.pavimentos[0].altura = 6.0
    assert cota_terreno_vento(e)[0] == 97.0


def test_vento_por_pavimento_oraculo_manual():
    r = vento_por_pavimento(edificio_exemplo())
    assert [(x.nome, x.z) for x in r] == [("Fundação", 0.0), ("Térreo", 0.0), ("Tipo 1", 3.0),
                                          ("Tipo 2", 6.0), ("Tipo 3", 9.0), ("Cobertura", 12.0)]
    z_calc = [5, 5, 5, 6, 9, 12]     # z < 5 m → 5 m
    for x, zc in zip(r, z_calc):
        assert x.s2 == pytest.approx(S2_ORACULO[zc], rel=1e-6)
        assert x.vk == pytest.approx(VK_ORACULO[zc], rel=1e-6)
        assert x.q == pytest.approx(Q_ORACULO[zc], rel=1e-6)
    f = fatores(edificio_exemplo())
    assert (f.s1, f.s3, f.cota_terreno) == (1.0, 1.0, 100.0)
    assert "5.2 a)" in f.origem_s1 and "D-10" in f.origem_s1


def test_pavimento_abaixo_do_terreno_nao_tem_vento():
    e = edificio_exemplo(cota_terreno=104.0)
    r = vento_por_pavimento(e)
    abaixo = [x for x in r if x.z < 0]
    assert [x.nome for x in abaixo] == ["Fundação", "Térreo", "Tipo 1"]
    assert all(x.s2 is None and x.vk is None and x.q is None for x in abaixo)
    # Tipo 2: z = 106 − 104 = 2 m → usa 5 m; Cobertura: z = 8 m.
    assert r[3].z == 2.0 and r[3].q == pytest.approx(Q_ORACULO[5], rel=1e-6)


def test_s1_do_usuario_entra_no_vk():
    # Talude: S1 = 1,20 informado → Vk = 40 × 1,20 × 1,0156180 = 48,74966 m/s na cobertura
    e = edificio_exemplo(caso_s1=CASO_S1_USUARIO, s1=1.20,
                         origens={"v0": "x", "s1": "estudo topográfico (teste)"})
    r = vento_por_pavimento(e)
    assert r[-1].vk == pytest.approx(48.74966, rel=1e-6)
    assert fatores(e).origem_s1 == "usuário: estudo topográfico (teste)"


def test_forcas_de_arrasto_oraculo_manual():
    # HIPÓTESE CONSERVADORA (D-11). Níveis distintos (z): 0 (Fundação + Térreo), 3, 6, 9, 12.
    # Faixas: [0; 1,5], [1,5; 4,5], [4,5; 7,5], [7,5; 10,5], [10,5; 12] → alturas 1,5; 3; 3; 3; 1,5 m.
    # q no topo da faixa: z = 1,5 e 4,5 → 5 m (0,8717769 kPa); 7,5 (0,9339871); 10,5 (0,9889689);
    # 12 (1,0116756).
    # Direção X+: Ca = 1,30, largura 20 m.
    #   F0 = 1,30 × 0,8717769 × 20 × 1,5 = 1,30 × 0,8717769 × 30 = 33,99930 kN
    #   F1 = 1,30 × 0,8717769 × 60 = 67,99860 kN
    #   F2 = 1,30 × 0,9339871 × 60 = 72,85099 kN
    #   F3 = 1,30 × 0,9889689 × 60 = 77,13957 kN
    #   F4 = 1,30 × 1,0116756 × 30 = 39,45535 kN
    #   Soma = 291,44381 kN
    # Direção Y+: Ca = 1,10, largura 12 m: F0 = 1,10 × 0,8717769 × 18 = 17,26118 kN;
    #   F4 = 1,10 × 1,0116756 × 18 = 20,03118 kN
    x, y = forcas_arrasto(edificio_exemplo())
    assert [n.nomes for n in x.niveis] == [("Fundação", "Térreo"), ("Tipo 1",), ("Tipo 2",), ("Tipo 3",), ("Cobertura",)]
    assert [n.altura_faixa for n in x.niveis] == [1.5, 3.0, 3.0, 3.0, 1.5]
    assert [n.z_superior for n in x.niveis] == [1.5, 4.5, 7.5, 10.5, 12.0]
    assert [n.area for n in x.niveis] == pytest.approx([30.0, 60.0, 60.0, 60.0, 30.0])
    esperado = [33.99930, 67.99860, 72.85099, 77.13957, 39.45535]
    assert [n.forca for n in x.niveis] == pytest.approx(esperado, rel=1e-6)
    assert x.total == pytest.approx(291.44381, rel=1e-6)
    assert (x.nome, x.angulo, y.angulo) == ("X+", 0.0, math.pi / 2)
    assert y.niveis[0].forca == pytest.approx(17.26118, rel=1e-6)
    assert y.niveis[-1].forca == pytest.approx(20.03118, rel=1e-6)


def test_forcas_com_terreno_entre_niveis():
    # Terreno na cota 104,00: z = −4, −1, 2, 5, 8 (níveis 100, 103, 106, 109, 112).
    # Faixas recortadas em z ≥ 0: nível 100: [−4; −2,5] → 0; 103: [−2,5; 0,5] → [0; 0,5];
    # 106: [0,5; 3,5]; 109: [3,5; 6,5]; 112: [6,5; 8].
    x = forcas_arrasto(edificio_exemplo(cota_terreno=104.0))[0]
    assert [n.altura_faixa for n in x.niveis] == pytest.approx([0.0, 0.5, 3.0, 3.0, 1.5])
    assert x.niveis[0].forca == 0.0
    # Nível 103: F = 1,30 × q(5 m) × 20 × 0,5 = 1,30 × 0,8717769 × 10 = 11,33310 kN
    assert x.niveis[1].forca == pytest.approx(11.33310, rel=1e-6)


def test_vento_ausente_ou_invalido_no_calculo():
    e = edificio_exemplo()
    e.vento = None
    with pytest.raises(VentoInvalido, match="não informado"):
        vento_por_pavimento(e)
    with pytest.raises(VentoInvalido):
        vento_por_pavimento(edificio_exemplo(categoria=""))


# --- validação -------------------------------------------------------------------------------

def _problemas(e, severidade=ERRO):
    return {p.caminho for p in validar(projeto_com(e)) if p.severidade == severidade}


def test_exemplo_valido_e_sem_vento_nao_acusa_nada():
    assert not {c for c in _problemas(edificio_exemplo()) if ".vento" in c}
    assert not {c for c in _problemas(edificio_exemplo(), AVISO) if ".vento" in c}
    e = edificio_exemplo()
    e.vento = None
    assert not any(".vento" in p.caminho for p in validar(projeto_com(e)))


@pytest.mark.parametrize("mexer, caminho", [
    (dict(v0=0.0), "edificios[0].vento.v0"),
    (dict(v0=-3.0), "edificios[0].vento.v0"),
    (dict(v0=math.nan), "edificios[0].vento.v0"),
    (dict(caso_s1="montanha"), "edificios[0].vento.caso_s1"),
    (dict(caso_s1=CASO_S1_USUARIO, s1=0.0, origens={"v0": "x", "s1": "y"}), "edificios[0].vento.s1"),
    (dict(caso_s1=CASO_S1_USUARIO, s1=1.2), "edificios[0].vento.origens"),
    (dict(categoria="VI"), "edificios[0].vento.categoria"),
    (dict(categoria=""), "edificios[0].vento.categoria"),
    (dict(classe="D"), "edificios[0].vento.classe"),
    (dict(grupo_s3=0), "edificios[0].vento.grupo_s3"),
    (dict(grupo_s3=6), "edificios[0].vento.grupo_s3"),
    (dict(grupo_s3=True), "edificios[0].vento.grupo_s3"),
    (dict(cota_terreno=math.inf), "edificios[0].vento.cota_terreno"),
])
def test_validacao_aponta_o_campo(mexer, caminho):
    assert caminho in _problemas(edificio_exemplo(**mexer))


def test_validacao_das_direcoes():
    e = edificio_exemplo()
    e.vento.direcoes[0].ca = 0.0
    e.vento.direcoes[1].largura = -1.0
    e.vento.direcoes.append(DirecaoVento("X+", 0.0, 1.0, 10.0, {}))   # nome repetido, Ca sem origem
    erros = _problemas(e)
    assert {"edificios[0].vento.direcoes[0].ca", "edificios[0].vento.direcoes[1].largura",
            "edificios[0].vento.direcoes[2].nome", "edificios[0].vento.direcoes[2].origens"} <= erros


def test_avisos_do_vento():
    avisos = _problemas(edificio_exemplo(v0=55.0, direcoes=[], origens={}), AVISO)
    assert {"edificios[0].vento.v0", "edificios[0].vento.direcoes", "edificios[0].vento.origens"} <= avisos
    assert "edificios[0].vento.s1" in _problemas(
        edificio_exemplo(caso_s1=CASO_S1_USUARIO, s1=0.8, origens={"v0": "x", "s1": "y"}), AVISO)


def test_edificio_acima_da_altura_gradiente_e_erro():
    # Categoria I: zg = 250 m. Cobertura a 112 − 100 = 12 m: ok. Terreno em −140: 252 m > 250.
    assert "edificios[0].vento" not in _problemas(edificio_exemplo(categoria="I"))
    assert "edificios[0].vento" in _problemas(edificio_exemplo(categoria="I", cota_terreno=-140.0))


def test_ids_das_direcoes_entram_na_verificacao_de_unicidade():
    e = edificio_exemplo()
    e.vento.direcoes[1].id = e.vento.direcoes[0].id
    assert "id" in _problemas(e)


# --- arquivo provisório ----------------------------------------------------------------------

def test_vento_ida_e_volta_pelo_arquivo(tmp_path):
    e = edificio_exemplo(cota_terreno=99.0, origens={"v0": "isopleta", "cota_terreno": "topografia"})
    projeto = projeto_com(e)
    caminho = salvar(projeto, tmp_path / "p.estructo.json")
    lido = abrir(caminho)
    assert lido.edificios[0].vento == e.vento
    assert isinstance(lido.edificios[0].vento.direcoes[0], DirecaoVento)
    assert vento_por_pavimento(lido.edificios[0]) == vento_por_pavimento(e)


def test_edificio_sem_vento_ida_e_volta(tmp_path):
    e = edificio_exemplo()
    e.vento = None
    lido = abrir(salvar(projeto_com(e), tmp_path / "p.estructo.json"))
    assert lido.edificios[0].vento is None


@pytest.mark.parametrize("versao", [1, 2])
def test_arquivo_antigo_sem_vento_abre_com_vento_ausente(versao):
    dados = para_dicionario(projeto_com(Edificio("Torre", pavimentos=[Pavimento("Térreo", 0.0, 3.0, "Térreo")])))
    del dados["projeto"]["edificios"][0]["vento"]
    dados["versao_formato"] = versao
    avisos: list[str] = []
    projeto = de_dicionario(json.loads(json.dumps(dados)), avisos)
    assert projeto.edificios[0].vento is None
    assert avisos == []


def test_arquivo_com_campo_de_vento_desconhecido_e_recusado():
    dados = para_dicionario(projeto_com(edificio_exemplo()))
    dados["projeto"]["edificios"][0]["vento"]["rajada"] = 1
    with pytest.raises(ArquivoInvalido, match="vento"):
        de_dicionario(dados)
    dados = para_dicionario(projeto_com(edificio_exemplo()))
    dados["projeto"]["edificios"][0]["vento"]["direcoes"][0]["cpe"] = 1
    with pytest.raises(ArquivoInvalido, match=r"direcoes\[0\]"):
        de_dicionario(dados)
    dados = para_dicionario(projeto_com(edificio_exemplo()))
    dados["projeto"]["edificios"][0]["vento"] = "forte"
    with pytest.raises(ArquivoInvalido):
        de_dicionario(dados)
    assert dados["formato"] == FORMATO
