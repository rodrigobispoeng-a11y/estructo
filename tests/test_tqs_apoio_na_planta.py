"""IP.1 (D-1370): «pilar» FUNDACAO … FICTICIO do TQS com apoio elástico (APO 'EC') numa planta elevada, como nas obras
da comparação de emissão (P309–P315 de uma cobertura; P903–P910 de cobertura e ático). No TQS (conferido nas duas obras):
- pórtico (.POR): um nó das vigas na cota da planta com as 6 molas do ELA na base («EEEEEE», UX UY UZ RX RY RZ) e
  nenhuma barra de pilar («Pilar 309 de fundação nasce no piso 5»);
- grelha (GREFOR.LST «Apoios elásticos contínuos», .GRE): o nó do apoio com UZ, RX e RY nas molas do CML (Rx, Ry, Tz).
LDF inventado no formato dos reais, com molas diferentes em cada grau para conferir a ordem; oráculos à mão (tf → kN
por 9,80665)."""
import pytest

from estructo.analitico import grelha, portico
from estructo.analitico import mola_laje
from estructo.modelo import ERRO, Criterio, Obra, Projeto, validar
from estructo.modelo.elementos import plantas_do_pilar, trechos_do_pilar
from estructo.tqs import ida
from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
from estructo.tqs.ldf import ler_ldf

# D-2330: oráculos com o peso próprio do pórtico pelo volume sem os encontros
pytestmark = pytest.mark.usefixtures("pp_portico_pelo_volume_antes_d2330")

FATOR = 9.80665

# Planta de baixo (cota 0): P1 (0; 0) e P2 (400; 0) cm nascem.
BAIXO = """GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
  P1 1 NAS
  P2 2 NAS
FIM
DIMENSOES
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
FIM
"""

# Planta de cima (cota 3,00): V1 de P1 a P2; V3 só entre os fictícios P8 (0; 300) e P9 (400; 300): sem o apoio elástico
# ela fica sem caminho até um apoio (como a V301 da cobertura real).
APO = ("APO 'EC' -\n         CML 0.020 0.030 0.010 ELA RX 0.040 ELA RY 0.040 ELA RZ 0.050 ELA TX -\n"
       "         0.060 ELA TY 0.060 ELA TZ 0.070")
CIMA = f"""GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 400.0, 300.0
 4 0.0, 300.0
  V1 EIXO 1P1 2P2
  V3 EIXO 4P8 3P9
  P1 1 MOR
  P2 2 MOR
  P8 4 FUNDACAO SVENTO NDETALHAR FICTICIO
  P9 3 FUNDACAO SVENTO NDETALHAR FICTICIO
FIM
DIMENSOES
  V1 S1 20.0/50.0
  V3 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P8 R 5.000/5.000  ANG 270.000 BASE 2.500000,2.500000 {APO}
  P9 R 5.000/5.000  ANG 270.000 BASE 2.500000,2.500000 {APO}
FIM
"""


def _importar(cima=CIMA):
    plantas = [PlantaTQS("Baixo", "Outro", 0.0, 3.0, ler_ldf(BAIXO, FATOR)),
               PlantaTQS("Cima", "Outro", 3.0, 3.0, ler_ldf(cima, FATOR))]
    return edificio_de_ldf("IP1", plantas, 25.0)


def test_ficticio_com_apoio_elastico_vira_apoio_na_planta():
    e, avisos = _importar()
    cima = e.pavimentos[1]
    p9 = next(p for p in e.pilares if p.nome == "P9")
    assert p9.apoio_na_planta and p9.ficticio and not p9.detalhar
    assert (p9.nasce_pavimento_id, p9.morre_pavimento_id) == (cima.id, cima.id)
    assert [(lc.pavimento_id, lc.b, lc.h) for lc in p9.lances] == [(cima.id, pytest.approx(0.05), pytest.approx(0.05))]
    assert (p9.x, p9.y) == pytest.approx((4.0, 3.0))
    assert p9.vinculo == "Elástico contínuo"
    # grelha (CML rx ry tz): Z 0,010 tf/m; giros: a menor de 0,020 e 0,030 tf·m/rad (hipótese D-1370)
    assert p9.mola_translacao == pytest.approx(0.010 * 9.80665)
    assert p9.mola_rotacao == pytest.approx(0.020 * 9.80665)
    # pórtico (ELA): RX = RY 0,040, RZ 0,050, TX = TY 0,060, TZ 0,070
    assert p9.mola_base_rotacao == pytest.approx(0.040 * 9.80665)
    assert p9.mola_base_torcao == pytest.approx(0.050 * 9.80665)
    assert p9.mola_base_horizontal == pytest.approx(0.060 * 9.80665)
    assert p9.mola_base_vertical == pytest.approx(0.070 * 9.80665)
    assert plantas_do_pilar(e, p9) == [] and trechos_do_pilar(e, p9) == []
    assert not any("sem os dados do bloco" in a for a in avisos)
    assert any("Cima: P9: fundação fictícia do TQS com apoio elástico" in a for a in avisos)
    assert any("giros da grelha diferentes" in a for a in avisos)
    assert not [p for p in validar(Projeto(obra=Obra("IP1"), edificios=[e])) if p.severidade == ERRO]


def test_portico_apoia_as_vigas_no_no_da_planta_com_as_6_molas():
    e, _ = _importar()
    proj = Projeto(obra=Obra("IP1"), edificios=[e])
    proj.criterios.append(Criterio("portico_mola_da_laje", 0.0, "edifício", e.id))   # as 6 molas do CML (D-1370)
    snap = portico.gerar(proj, e)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
    ids = {p.nome: p.id for p in e.pilares}
    assert not [b for b in snap.barras if b.origem and b.origem[0].elemento_id in (ids["P8"], ids["P9"])]
    nos = {n.id: n for n in snap.nos}
    v = {nos[x.no].x: x for x in snap.vinculos if any(o.elemento_id == ids["P9"] for o in x.origem)}
    (vp9,) = v.values()
    no = nos[vp9.no]
    assert (no.x, no.y, no.z) == pytest.approx((4.0, 3.0, 3.0))
    assert vp9.restricoes == (False,) * 6
    k = 9.80665
    assert dict(vp9.molas) == pytest.approx({"UX": 0.06 * k, "UY": 0.06 * k, "UZ": 0.07 * k, "RX": 0.04 * k,
                                             "RY": 0.04 * k, "RZ": 0.05 * k})
    # a V3 tem nó no apoio: alguma barra dela chega ao nó do P9
    v3 = next(x for x in e.pavimentos[1].vigas if x.nome == "V3")
    (b9,) = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == v3.id and vp9.no in (b.no_i, b.no_j)]
    # sem o trecho flexível P1 no apoio (a barra do TQS chega direto ao nó); na V1, nos pilares de verdade, ele fica
    assert (b9.mola_i if b9.no_i == vp9.no else b9.mola_j) is None
    v1 = next(x for x in e.pavimentos[1].vigas if x.nome == "V1")
    assert all(b.mola_i is not None and b.mola_j is not None for b in snap.barras
               if b.origem and b.origem[0].elemento_id == v1.id and b.tipo == "portico")


def test_sem_o_apoio_a_v3_fica_sem_caminho():
    """Contraprova: sem o APO a fundação não entra (aviso de antes) e o pórtico acusa o mecanismo da V3."""
    sem = CIMA.replace(APO, "")
    e, avisos = _importar(sem)
    assert any("fundação P9 sem os dados do bloco no LDF" in a for a in avisos)
    snap = portico.gerar(Projeto(obra=Obra("IP1"), edificios=[e]), e)
    assert any(d.codigo == "K2-SEM-APOIO" for d in snap.diagnosticos)


def test_grelha_tem_o_apoio_elastico_continuo_com_as_molas_do_cml():
    e, _ = _importar()
    cima = e.pavimentos[1]
    snap = grelha.gerar(Projeto(obra=Obra("IP1"), edificios=[e]), e, cima.id)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
    p9 = next(p for p in e.pilares if p.nome == "P9")
    (vp9,) = [x for x in snap.vinculos if any(o.elemento_id == p9.id for o in x.origem)]
    k = 9.80665
    assert dict(vp9.molas) == pytest.approx({"UZ": 0.01 * k, "RX": 0.02 * k, "RY": 0.02 * k})


def test_ida_leva_o_apoio_com_as_molas_do_ldf():
    """D-2940: a seção e as molas voltam ao TQS com os números do LDF (CML 0,020/0,030/0,010: a menor dos giros)."""
    e, _ = _importar()
    pac = ida.pacote(e, Projeto(obra=Obra("IP1"), edificios=[e]))
    assert [p["nome"] for p in pac["pilares"]] == ["P1", "P2"]
    baixo, cima = pac["plantas"]
    assert "apoios_planta" not in baixo
    p8, p9 = cima["apoios_planta"]
    assert (p8["nome"], p9["nome"]) == ("P8", "P9")
    assert (p9["secao"], p9["b"], p9["h"], p9["centro"]) == ("R", 5.0, 5.0, [400.0, 300.0])
    assert p9["ela"] == [0.04, 0.04, 0.05, 0.06, 0.06, 0.07]
    assert p9["cml"] == [0.02, 0.02, 0.01]
    assert p9["ficticio"] is True and p9["detalhar"] is False
    assert not any("apoio na planta" in a for a in pac["avisos"])


def test_ponte_lanca_o_apoio_e_a_viga_nao_vira_cruzamento():
    from tools.tqs_ponte import montar_no_tqs as m
    e, _ = _importar()
    pac = ida.pacote(e, Projeto(obra=Obra("IP1"), edificios=[e]))
    ops = m.plano(pac)[0]
    apoios = [op for op in ops if op[0] == "apoio_planta"]
    assert [(op[1], op[2], op[3]) for op in apoios] == [("Cima", "P8", 8), ("Cima", "P9", 9)]
    assert ops.index(apoios[-1]) < min(i for i, op in enumerate(ops) if op[0] == "viga")
    assert len(m.pilares_da_planta(pac, "Cima")) == 4 and not m.pilares_da_planta(pac, "Baixo")


@pytest.mark.parametrize("tipos,classes", [
    (("Subsolo", "Outro", "Térreo", "Tipo", "Cobertura"), [2, 2, 3, 7, 8]),
    (("Outro", "Outro", "Térreo", "Tipo"), [3, 3, 3, 7]),
    (("Fundação", "Térreo", "Outro", "Outro"), [1, 3, 7, 7]),
    (("Fundação", "Fundação", "Térreo"), [1, 2, 3]),                                    # D-3793
    (("Fundação", "Subsolo", "Térreo", "Garagem", "Tipo"), [1, 2, 3, 6, 7]),            # D-3793
    (("Fundação", "Térreo", "Garagem", "Mezanino", "Tipo"), [1, 3, 4, 4, 7]),           # D-3793
])
def test_classe_do_pavimento_sem_classe_nao_quebra_a_ordem(tipos, classes):
    """D-2941: medido no TQS V26: «Outro» como Tipo (7) entre Subsolo e Térreo impede de gravar o edifício; com a classe
    do piso de baixo (2) grava."""
    plantas = [{"tipo": t, "classe": ida.CLASSES[t]} for t in tipos]
    ida._classes_em_ordem(plantas)
    assert [p["classe"] for p in plantas] == classes


def test_viga_so_nos_apoios_tem_os_dois_apoios_no_detalhe():
    """O TQS detalha a V301 do ático apoiada nos fictícios; antes: «A viga não tem apoio»."""
    from estructo.vigas.entrada import entrada_da_viga
    e, _ = _importar()
    cima = e.pavimentos[1]
    v3 = next(x for x in cima.vigas if x.nome == "V3")
    ent = entrada_da_viga(e, cima.id, v3.id)
    assert [a.nome for a in ent.apoios] == ["P8", "P9"]


def test_apoio_nao_entra_no_detalhamento_dos_pilares():
    from estructo.aplicacoes import pilares_do_modelo as pm
    e, _ = _importar()
    feitos, avisos = pm._armados(e)
    assert [p.nome for p, *_r in feitos] == ["P1", "P2"]
    assert not any("P8" in a or "P9" in a for a in avisos)


def test_com_a_mola_da_laje_o_apoio_na_planta_tem_uz_e_giros_da_grelha():
    """IP.2c/2d (D-1372): no pórtico, UZ, RX e RY do apoio elástico passam a ser a rigidez da grelha da planta no nó do
    apoio (inversa da flexibilidade, oráculo em test_pilar_nasce_laje_ip2); UX, UY e RZ ficam as do CML (o plano)."""
    e, _ = _importar()
    proj = Projeto(obra=Obra("IP1"), edificios=[e])
    proj.criterios.append(Criterio("portico_apoio_na_planta_com_laje", 1.0, "edifício", e.id))   # antes da D-3137
    snap = portico.gerar(proj, e)
    ids = {p.nome: p.id for p in e.pilares}
    (vp9,) = [x for x in snap.vinculos if any(o.elemento_id == ids["P9"] for o in x.origem)]
    k = 9.80665
    planta = snap.no(vp9.no)
    pav = next(p for p in e.pavimentos if abs(p.cota - planta.z) < 1e-6)
    kz, krx, kry, _no = mola_laje.molas_no_ponto(proj, e, pav.id, 1, (planta.x, planta.y), no_do_apoio=ids["P9"])
    assert dict(vp9.molas) == pytest.approx({"UX": 0.06 * k, "UY": 0.06 * k, "UZ": kz, "RX": krx, "RY": kry,
                                             "RZ": 0.05 * k})
    assert kz > 0.0 and krx > 0.0 and kry > 0.0   # aqui sem laje: só a ponta da V3 e a mola da grelha (0,01 tf/m)


# VI.10d9c (D-1674): viga de equilíbrio apoiada direto na fundação, sem pilar (OBRA-4 LAZER, V801 «221P8902» com o
# P8902 'BE2' FUNDACAO de 70 × 70 e os números do bloco). No TQS: na grelha o apoio é um pilar como os outros
# (GREFOR.LST «Viga 801 apoio pilar 8902», Lapo = Capo = 0,70); no pórtico, nó na cota da planta com «EERRRE» (Z e giros
# X e Y travados) e nenhuma barra. Aqui a V3 vai do P8 (fundação sem pilar) ao P2 (pilar de verdade).
BLOCO = ("FUNDACAO 1 1 50.0 25.0 1 70.00 70.00 70.00 1 0 40.00 -\n"
         "         5.00 0.00 0.00 35.00 1200.00 0.000 1.960 0.343")
CIMA_BLOCO = f"""GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 400.0, 300.0
 4 0.0, 300.0
  V1 EIXO 1P1 2P2
  V3 EIXO 4P8 3N
  V4 EIXO 2P2 3AV3
  P1 1 MOR
  P2 2 MOR
  P8 'B8' 4 FUNDACAO SVENTO
FIM
DIMENSOES
  V1 S1 20.0/50.0
  V3 S1 20.0/50.0
  V4 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P8 R 70.000/70.000 BASE 35.000000,35.000000 DFS 50.000 -
         {BLOCO}
FIM
"""


def test_viga_apoiada_direto_na_fundacao_vira_apoio_na_planta_rigido():
    e, avisos = _importar(CIMA_BLOCO)
    cima = e.pavimentos[1]
    p8 = next(p for p in e.pilares if p.nome == "P8")
    assert p8.apoio_na_planta and p8.ficticio and not p8.detalhar
    assert p8.vinculo == "Conforme critérios" and p8.titulo_tqs == "B8"
    assert (p8.nasce_pavimento_id, p8.morre_pavimento_id) == (cima.id, cima.id)
    assert [(lc.b, lc.h) for lc in p8.lances] == [(pytest.approx(0.70), pytest.approx(0.70))]
    assert (p8.x, p8.y) == pytest.approx((0.0, 3.0))
    assert any("Cima: B8: viga apoiada direto na fundação, sem pilar" in a for a in avisos)
    assert not [p for p in validar(Projeto(obra=Obra("IP1"), edificios=[e])) if p.severidade == ERRO]


def test_fundacao_sob_viga_e_apoio_da_grelha_e_do_portico():
    """Grelha: o apoio do P8 com as molas G7 do critério (como um pilar), sem erro. Pórtico: vínculo da base dos
    critérios, sem barra de pilar e sem a mola da laje (IP.2c só no elástico); a V3 descarrega no nó da planta, ligado
    ao apoio 0,10 m abaixo só pelo trecho P1 do TQS (D-1862, `test_portico_p1_apoio_d1862.py`)."""
    e, _ = _importar(CIMA_BLOCO)
    cima = e.pavimentos[1]
    proj = Projeto(obra=Obra("IP1"), edificios=[e])
    p8 = next(p for p in e.pilares if p.nome == "P8")
    g = grelha.gerar(proj, e, cima.id)
    assert not [d for d in g.diagnosticos if d.gravidade == "erro"], g.diagnosticos
    assert [x for x in g.vinculos if any(o.elemento_id == p8.id for o in x.origem)]
    snap = portico.gerar(proj, e)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
    barras = [b for b in snap.barras if b.origem and b.origem[0].elemento_id == p8.id]
    assert [b.origem[0].motivo for b in barras] == ["ligacao_apoio"]
    (vp8,) = [x for x in snap.vinculos if any(o.elemento_id == p8.id for o in x.origem)]
    no = snap.no(vp8.no)
    assert (no.x, no.y, no.z) == pytest.approx((0.0, 3.0, 2.9))
    assert vp8.restricoes[2] and vp8.restricoes[3] and vp8.restricoes[4]     # Z e giros X e Y travados, como o TQS


def test_fundacao_com_pilar_nascendo_nao_vira_apoio():
    com_pilar = CIMA_BLOCO.replace("  P8 'B8' 4 FUNDACAO SVENTO", "  P7 4 NAS AP8\n  P8 'B8' 4 FUNDACAO RP7 SVENTO")
    com_pilar = com_pilar.replace("  P8 R 70.000", "  P7 R 30.000/30.000 BASE 15.000000,15.000000\n  P8 R 70.000")
    e, avisos = _importar(com_pilar)
    assert not any(p.nome == "P8" for p in e.pilares)
    assert not any("viga apoiada direto na fundação" in a for a in avisos)


# VI.10d9e (D-1780): a reação do apoio na planta entra no bloco sob a viga (OBRA-4 BE2–BE4). V3 de 4,00 m entre os
# eixos de dois blocos de uma estaca iguais (P8 e P9, sem pilar), 20 × 50: por simetria e equilíbrio, cada bloco recebe
# metade do peso da viga: R = 0,20 · 0,50 · 25 kN/m³ · 4,00 m / 2 = 5,0 kN (característica) e 1,4 · 5,0 = 7,0 kN (ELU).
CIMA_DOIS_BLOCOS = f"""GEOMETRIA
 1 0.0, 0.0
 2 400.0, 0.0
 3 400.0, 300.0
 4 0.0, 300.0
  V1 EIXO 1P1 2P2
  V3 EIXO 4P8 3P9
  P1 1 MOR
  P2 2 MOR
  P8 'B8' 4 FUNDACAO SVENTO
  P9 'B9' 3 FUNDACAO SVENTO
FIM
DIMENSOES
  V1 S1 20.0/50.0
  V3 S1 20.0/50.0
  P1 R 30.000/30.000 BASE 15.000000,15.000000
  P2 R 30.000/30.000 BASE 15.000000,15.000000
  P8 R 70.000/70.000 BASE 35.000000,35.000000 -
         {BLOCO}
  P9 R 70.000/70.000 BASE 35.000000,35.000000 -
         {BLOCO}
FIM
"""


def test_bloco_sob_a_viga_tem_o_apoio_como_pilar_com_a_secao_do_ficticio():
    """O bloco lista o apoio na planta; a carga entra pela seção do pilar fictício do TQS (Xpil × Ypil = 50 × 25 cm,
    números 3 e 4 depois de FUNDACAO), centrada no apoio."""
    from estructo.modelo.blocos import para_contrato
    e, _ = _importar(CIMA_DOIS_BLOCOS)
    cima = e.pavimentos[1]
    por_nome = {p.nome: p for p in e.pilares}
    b8 = next(b for b in cima.blocos if b.nome == "B8")
    assert b8.pilares == [por_nome["P8"].id]
    (pil,) = para_contrato(e, cima.id, b8).pilares
    xs = [x for x, _ in pil.contorno()]
    ys = [y for _, y in pil.contorno()]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((0.50, 0.25))
    assert (pil.x, pil.y) == pytest.approx((0.0, 0.0), abs=1e-9)          # centro do apoio = centro do bloco
    assert not [p for p in validar(Projeto(obra=Obra("IP1"), edificios=[e])) if p.severidade == ERRO]


def test_reacao_do_apoio_chega_ao_bloco_e_ele_e_dimensionado():
    from estructo.fundacoes.blocos import processamento as pr
    from estructo.fundacoes.blocos import uma_estaca as ue
    from estructo.modelo.blocos import para_contrato
    e, _ = _importar(CIMA_DOIS_BLOCOS)
    cima = e.pavimentos[1]
    proj = Projeto(obra=Obra("IP1"), edificios=[e])
    r = pr.processar(proj, e)
    for nome in ("B8", "B9"):
        (item,) = [x for x in r.blocos.values() if x.nome == nome]
        assert item.combinacoes, r.avisos
        car = [sum(f.N for f in c.carregamento.esforcos.values()) for c in item.combinacoes
               if c.finalidade == "característica"]
        elu = [sum(f.N for f in c.carregamento.esforcos.values()) for c in item.combinacoes if c.finalidade == "ELU"]
        assert max(car) == pytest.approx(5.0, abs=0.01)
        assert max(elu) == pytest.approx(7.0, abs=0.01)
        assert item.armacao is not None and not item.erro_armacao
        # D-1780: o momento do apoio (o nó travado nos giros X e Y, viga engastada) fica com a viga; o bloco de uma
        # estaca recebe só a normal
        assert all(f.Mx == 0.0 and f.My == 0.0 for c in item.combinacoes for f in c.carregamento.esforcos.values())
        assert any("D-1780" in a for a in item.avisos)
    # fendilhamento de Mörsch (D-250) com a seção do fictício: T = 0,25 · Nd · (1 − a/b), b = 0,70 m
    b8 = next(b for b in cima.blocos if b.nome == "B8")
    f = ue.fendilhamento(para_contrato(e, cima.id, b8), 7.0)
    assert f.tx == pytest.approx(0.25 * 7.0 * (1 - 0.50 / 0.70))
    assert f.ty == pytest.approx(0.25 * 7.0 * (1 - 0.25 / 0.70))


def test_ida_deixa_o_bloco_sob_a_viga_de_fora_como_antes():
    """O apoio na planta sem molas não vai ao TQS (D-1674); o bloco sob ele segue fora da ida, sem «RP» de pilar inexistente."""
    e, _ = _importar(CIMA_DOIS_BLOCOS)
    pac = ida.pacote(e, Projeto(obra=Obra("IP1"), edificios=[e]))
    assert [p["nome"] for p in pac["pilares"]] == ["P1", "P2"]
    assert any("bloco B8: sem pilar ou sem estacas" in a for a in pac["avisos"])


def test_bloco_girado_fora_dos_15_graus_fica_alinhado_no_sistema_local():
    """D-1781 (OBRA-4 BE2 a 118,409°): o giro do bloco é o ANG do TQS, que alinha o contorno com o x local, não o 0°
    do empate; o contorno local fica um quadrado de lados paralelos a x e y (o detalhe aceita)."""
    import math
    from estructo.modelo.blocos import para_contrato
    girado = CIMA_DOIS_BLOCOS.replace("  P8 R 70.000/70.000 BASE", "  P8 R 70.000/70.000 ANG 118.409 BASE", 1)
    e, _ = _importar(girado)
    cima = e.pavimentos[1]
    b8 = next(b for b in cima.blocos if b.nome == "B8")
    assert math.degrees(b8.angulo) == pytest.approx(118.409, abs=1e-6)
    xs = sorted({round(x, 6) for x, _ in b8.contorno})
    ys = sorted({round(y, 6) for _, y in b8.contorno})
    assert xs == pytest.approx([-0.35, 0.35]) and ys == pytest.approx([-0.35, 0.35])
    # o fictício 50 × 25 nos eixos do apoio (118,409°, os do bloco): 50 em x local e 25 em y local, como o TQS
    (pil,) = para_contrato(e, cima.id, b8).pilares
    xs = [x for x, _ in pil.contorno()]
    ys = [y for _, y in pil.contorno()]
    assert (max(xs) - min(xs), max(ys) - min(ys)) == pytest.approx((0.50, 0.25))


def test_apoio_na_planta_fica_so_com_as_molas_do_ela_sem_a_rigidez_da_laje():
    """D-2048 (FOR0001.POR do TQS V22 em Modelo VI, obra real com 7 apoios assim na cobertura): o nó do apoio fica só
    com as 6 molas do ELA, mesmo com portico_mola_da_laje no padrão (1): a laje já está no pórtico e a rigidez da
    grelha no nó a contaria duas vezes. D-3137 (FOR0001.POR da OBRA-12, Modelo IV, nós 346 a 349 com 0,01 nas 6 molas): no
    IV também. Contraprova: com o critério em 1, no IV, a mola UZ vem da grelha (D-1372), não do ELA."""
    k = 9.80665
    ela = {"UX": 0.06 * k, "UY": 0.06 * k, "UZ": 0.07 * k, "RX": 0.04 * k, "RY": 0.04 * k, "RZ": 0.05 * k}

    def molas(modelo, com_laje=0.0):
        e, _ = _importar()
        e.modelo_estrutural = modelo
        proj = Projeto(obra=Obra("IP1"), edificios=[e])
        if com_laje:
            proj.criterios.append(Criterio("portico_apoio_na_planta_com_laje", com_laje, "edifício", e.id))
        snap = portico.gerar(proj, e)
        assert not [d for d in snap.diagnosticos if d.gravidade == "erro"], snap.diagnosticos
        p9 = next(p for p in e.pilares if p.nome == "P9")
        (v,) = [x for x in snap.vinculos if any(o.elemento_id == p9.id for o in x.origem)]
        return dict(v.molas)

    assert molas("VI") == pytest.approx(ela)
    assert molas("IV") == pytest.approx(ela)
    assert molas("IV", 1.0)["UZ"] != pytest.approx(ela["UZ"])
