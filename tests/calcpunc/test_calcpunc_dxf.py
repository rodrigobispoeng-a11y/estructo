"""DXF do detalhamento (exportar_dxf, decisão D24): lido de volta pelo ezdxf, auditoria sem
erros, camadas e cores, unidade cm, cotas como entidades de cota, "%%c" nos textos e vários
pilares lado a lado sem sobreposição."""

import io

import ezdxf
import pytest

from estructo.puncao.calcpunc import detalhamento as dt
from estructo.puncao.calcpunc import exportar_dxf
from estructo.puncao.calcpunc import parametros as pm
from estructo.puncao.calcpunc import projeto as pj


def pilar(**mudancas) -> dict:
    p = pj.novo_pilar(mudancas.pop("nome", "P1"))
    p.update(mudancas)
    return p


def desenho_de(p: dict, crit: pm.Criterios = pm.CRITERIOS_NBR, escala: int = 25,
               contornos: bool = False) -> dt.Desenho:
    res, erro = pj.calcular_pilar(p, crit)
    assert res is not None, erro
    return dt.desenho(res, dt.detalhar(res), escala, contornos)


def ler(dados: bytes):
    return ezdxf.read(io.StringIO(dados.decode("utf-8")))


@pytest.fixture(scope="module")
def doc_fechado():
    return ler(exportar_dxf.dxf_bytes([desenho_de(pilar(), contornos=True)]))


def test_le_de_volta_e_audita_sem_erros(doc_fechado):
    auditoria = doc_fechado.audit()
    assert not auditoria.has_errors, [str(e) for e in auditoria.errors]
    assert doc_fechado.dxfversion == "AC1024"                      # R2010
    assert doc_fechado.header["$INSUNITS"] == 5                    # cm
    assert doc_fechado.header["$MEASUREMENT"] == 1


def test_camadas_cores_e_tipos_de_linha(doc_fechado):
    for nome, (aci, _, _) in dt.CAMADAS.items():
        camada = doc_fechado.layers.get(nome)
        assert camada.color == aci, nome
    assert doc_fechado.layers.get(dt.PORTA).color == 150           # azul claro no fundo preto
    assert doc_fechado.layers.get(dt.CONTORNOS).dxf.linetype == "DASHED"
    assert doc_fechado.layers.get(dt.ARMADURA).dxf.linetype == "Continuous"
    assert "DASHED" in doc_fechado.linetypes
    msp = doc_fechado.modelspace()
    usadas = {e.dxf.layer for e in msp}
    assert {dt.PILAR, dt.ARMADURA, dt.PORTA, dt.COTAS, dt.TEXTOS, dt.TABELA,
            dt.CONTORNOS} <= usadas
    # estribos fechados em planta: tracejados (DASHED), com o ltscale do tracejado ajustado
    estribos = [e for e in msp.query("LINE") if e.dxf.layer == dt.ARMADURA]
    assert estribos and all(e.dxf.linetype == "DASHED" and e.dxf.ltscale > 0 for e in estribos)
    porta = [e for e in msp.query("LINE") if e.dxf.layer == dt.PORTA]
    assert len(porta) == 6 + 8 and all(e.dxf.linetype == "BYLAYER" for e in porta)  # 8: D28


def test_pilar_preenchido_por_baixo(doc_fechado):
    """A seção do pilar tem um HATCH sólido cinza na camada PUNC-PILAR, escrito antes dos
    porta-estribos (que passam sobre as faces e cobririam o contorno)."""
    msp = list(doc_fechado.modelspace())
    hachuras = [e for e in msp if e.dxftype() == "HATCH"]
    assert len(hachuras) == 1
    h = hachuras[0]
    assert (h.dxf.layer, h.dxf.color, h.dxf.solid_fill) == (dt.PILAR, 8, 1)
    assert msp.index(h) < min(msp.index(e) for e in msp if e.dxf.layer == dt.PORTA)
    doc = ler(exportar_dxf.dxf_bytes([desenho_de(pilar(secao="circular", diametro=40.0))]))
    assert any(e.dxftype() == "HATCH" for e in doc.modelspace())


def test_estilos_de_texto_e_de_cota(doc_fechado):
    assert doc_fechado.styles.get("PUNC").dxf.font == "arial.ttf"
    estilo = doc_fechado.dimstyles.get("PUNC")
    t = 0.2 * 25
    assert estilo.dxf.dimtxt == pytest.approx(t)
    assert estilo.dxf.dimblk.lstrip("_") == "ARCHTICK"            # traço oblíquo
    assert estilo.dxf.dimtad == 1 and estilo.dxf.dimzin == 8 and estilo.dxf.dimdec == 1
    assert chr(estilo.dxf.dimdsep) == ","
    assert all(t.dxf.style == "PUNC" for t in doc_fechado.modelspace().query("TEXT"))


def test_cotas_sao_entidades_de_cota(doc_fechado):
    msp = doc_fechado.modelspace()
    cotas = list(msp.query("DIMENSION"))
    des = desenho_de(pilar(), contornos=True)
    assert len(cotas) == sum(isinstance(i, dt.Cota) for i in des.itens) > 0
    assert all(c.dxf.layer == dt.COTAS and c.dxf.dimstyle == "PUNC" for c in cotas)
    assert all(c.get_geometry_block() is not None for c in cotas)        # render()
    textos = {c.dxf.text for c in cotas}
    assert {"7", "11"} <= textos


def test_diametro_vira_codigo_do_autocad(doc_fechado):
    textos = [t.dxf.text for t in doc_fechado.modelspace().query("TEXT")]
    assert "4x3 N2 %%c8 C/11 C=74" in textos
    assert "2x2 N4 %%c8 C=128" in textos and "(porta-estribo)" in textos
    assert not any("Ø" in t for t in textos)
    # pilar circular: a cota do diâmetro também
    des = desenho_de(pilar(secao=pj.CIRCULAR, diametro=40.0))
    cotas = [c.dxf.text for c in ler(exportar_dxf.dxf_bytes([des])).modelspace().query(
        "DIMENSION")]
    assert "%%c40" in cotas
    assert exportar_dxf.texto_cad("Ø6,3 e ø8") == "%%c6,3 e %%c8"


def test_textos_e_alturas_do_desenho():
    des = desenho_de(pilar(carregamentos=[["C1", 20.0, 7.0, 5.0]]), pm.CRITERIOS_ALTERNATIVO)
    msp = ler(exportar_dxf.dxf_bytes([des])).modelspace()
    textos = {t.dxf.text: t for t in msp.query("TEXT")}
    assert "24 N1 %%c8 C=102" in textos
    # título de 4 mm em todo detalhe de armadura (Eng. Rodrigo, 27/11/2026): 2 × o texto de 2 mm
    assert textos["ARMADURA DE PUNÇÃO – P1"].dxf.height == pytest.approx(2.0 * 5.0)
    assert textos["P1"].dxf.layer == dt.PILAR
    circulos = [c for c in msp.query("CIRCLE") if c.dxf.layer == dt.ARMADURA]
    assert len(circulos) == 24 * 4                     # uma perna por alinhamento e linha
    assert all(c.dxf.radius == pytest.approx(0.8) for c in circulos)


def test_escala_1_50_e_studs():
    p = pilar(puncao={"tipo": pm.STUD, "phi": 10.0})
    des = desenho_de(p, escala=50)
    doc = ler(exportar_dxf.dxf_bytes([des]))
    assert not doc.audit().has_errors
    assert doc.dimstyles.get("PUNC").dxf.dimtxt == pytest.approx(10.0)
    assert any("T1" in t.dxf.text for t in doc.modelspace().query("TEXT"))


def _caixas_no_dxf(doc) -> list[tuple[float, float]]:
    """Faixa em x dos textos "ARMADURA DE PUNÇÃO – ..." e de tudo o que vem depois, por título."""
    return sorted(t.dxf.insert[0] for t in doc.modelspace().query("TEXT")
                  if t.dxf.text.startswith("ARMADURA DE PUNÇÃO"))


def test_varios_pilares_lado_a_lado_sem_sobreposicao():
    p1 = pilar()
    p2 = pilar(nome="P2", posicao="canto_sup_esq")
    p3 = pilar(nome="P3", carregamentos=[["C1", 3.0, 0.0, 0.0]])        # dispensa armadura
    desenhos = [desenho_de(p1), desenho_de(p2), desenho_de(p3),
                dt.desenho_sem_calculo("P4", "Não foi possível calcular: informe o fck.")]
    deslocamentos = exportar_dxf.deslocamentos(desenhos)
    assert deslocamentos[0] == (0.0, 0.0)
    caixas = [(d.caixa[0] + dx, d.caixa[1] + dy, d.caixa[2] + dx, d.caixa[3] + dy)
              for d, (dx, dy) in zip(desenhos, deslocamentos)]
    for a, b in zip(caixas, caixas[1:]):
        assert b[0] >= a[2] + 10 * 5.0 - 1e-6                       # 10 alturas de texto
        assert b[3] == pytest.approx(caixas[0][3])                    # topos alinhados
    doc = ler(exportar_dxf.dxf_bytes(desenhos))
    assert not doc.audit().has_errors
    titulos = _caixas_no_dxf(doc)
    assert len(titulos) == 4
    textos = [t.dxf.text for t in doc.modelspace().query("TEXT")]
    assert "ARMADURA DE PUNÇÃO – P4" in textos
    assert any(t.startswith("Dispensa armadura") for t in textos)
    # cada entidade cai dentro da caixa do seu desenho (nada de um pilar invade o outro)
    for e in doc.modelspace().query("CIRCLE"):
        x = e.dxf.center[0]
        assert sum(c[0] - 1e-6 <= x <= c[2] + 1e-6 for c in caixas) == 1


def test_abertura_e_contornos_audit():
    p = pilar(furos=[[20.0, 15.0, 0.0, 45.0]])
    des = desenho_de(p, contornos=True)
    doc = ler(exportar_dxf.dxf_bytes([des]))
    assert not doc.audit().has_errors
    msp = doc.modelspace()
    assert any(e.dxf.layer == dt.FUROS for e in msp)
    assert any(e.dxftype() == "ARC" and e.dxf.layer == dt.CONTORNOS for e in msp)
    assert "A1" in [t.dxf.text for t in msp.query("TEXT")]
