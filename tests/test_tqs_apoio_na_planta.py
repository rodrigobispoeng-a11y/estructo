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


def test_ida_deixa_o_apoio_de_fora_com_aviso():
    e, _ = _importar()
    pac = ida.pacote(e, Projeto(obra=Obra("IP1"), edificios=[e]))
    assert [p["nome"] for p in pac["pilares"]] == ["P1", "P2"]
    assert any("P8, P9: apoio elástico na planta" in a for a in pac["avisos"])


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
