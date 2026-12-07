"""Textos afastados das linhas e uns dos outros nos detalhes de lajes, escadas e muros (P.12d6f, 07/12/2026; regra do
Eng. Rodrigo de 22/11/2026: textos de chamada afastados das linhas de ferro e de cota em todos os detalhes). Estende o
teste de vigas, blocos e sapatas (`test_colisao_textos_detalhes`, PR #1097) às plantas de armação das lajes, às escadas
e aos muros do edifício-modelo e das calculadoras.

Oráculo geométrico, independente dos geradores (`estructo/desenho/colisao_textos.py`): cada texto vira o seu retângulo
e cada linha desenhada os seus segmentos; nenhum retângulo de texto pode cruzar outro nem um segmento. Duas medidas da
largura: a letra média (0,8 da altura) e a dos traços da Romans (`fonte_romans.largura_do_texto`).

Fora da conta, de propósito: a tarja «IMPOSSÍVEL DIMENSIONAR» (vai por cima do elemento recusado, decisão de 07/12) e,
nas lajes, os blocos de enchimento da nervurada e da treliçada (`laje_desenho.N_ENCHIMENTO`): são o fundo da laje
inteira, como na prancha do TQS, e toda chamada fica sobre eles.

Limite conhecido (fila P.12d6g no HANDOFF): na laje com furo ou abertura fora da dispensa (L4 do Térreo, abertura A1; L6
do Tipo), as barras cortadas, o reforço em cata-vento e as barras inteiras da faixa vizinha ocupam a volta do furo em
1:50 e alguns textos ainda encostam. Nessas lajes o teste só aceita choque DENTRO da caixa da laje; no resto da planta,
nenhum.

O que o teste achou e foi corrigido (antes → depois, plantas do modelo, largura da Romans): 153 → 16 choques, todos na
volta dos dois furos (negativo sobre a viga em uma linha que cabia em duas numa metade; chamadas e faixas só passavam
pelo resolvedor quando havia texto sobre texto; barra representativa sobre o título do pilar; título da viga começando
sobre a viga que chega no canto; largura do estribo de 2 ramos encostada no hexágono; «TELA» do detalhe de emenda nas
pontas dos traços da diagonal); escada curta com o «SOBE» sobre a divisa do 1º degrau; muro de 3 m com a chamada do
estribo do dente entrando nas notas."""
import pytest

from estructo.desenho import colisao_textos as ct
from estructo.desenho import documento as dd
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.desenho.tarja_igualado import N_TARJA_IMPOSSIVEL, TEXTO_IMPOSSIVEL
from estructo.modelo.elementos import DesenhoPlanta

LARGURAS = {"letra média": None, "Romans": largura_do_texto}


# ------------------------------------------------------------------------------------------- o oráculo, à mão
def test_tarja_impossivel_fica_fora_da_conta():
    """A tarja a 45° cruza a geometria de propósito: o texto dela e as linhas do nível da tarja não contam. Um texto
    comum no mesmo lugar conta (o «N1» de 2 mm a 1:50 cortado pela linha y = 0,05, como no teste de vigas)."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    tarja = dd.ObjetoDesenho(nivel=N_TARJA_IMPOSSIVEL, anotacao=DesenhoPlanta(
        tipo="Texto", pontos=[(0.0, 0.0)], texto=TEXTO_IMPOSSIVEL, altura_texto=2.0))
    linha = dd.ObjetoDesenho(primitiva=Primitiva("Linha", [(-1.0, 0.05), (3.0, 0.05)]))
    doc = dd.DocumentoDesenho(tipo="armadura_viga", nome="t", escala=50, objetos=[tarja, linha])
    assert ct.colisoes(doc) == []
    doc.objetos.append(dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Texto", pontos=[(0.0, 0.0)], texto="N1",
                                                               altura_texto=2.0)))
    assert ct.colisoes(doc) == ["«N1» × linha (-1.0, 0.05)–(3.0, 0.05)"]


# ------------------------------------------------------------------------------------------- edifício-modelo
@pytest.fixture(scope="module")
def modelo():
    from estructo.aplicacoes import detalhar as dt
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    zonas = {}                         # caixa das lajes com furo ou abertura, por pavimento (o limite conhecido)
    for pav in e.pavimentos:
        furos = [list(f) for laje in pav.lajes for f in laje.furos] + \
            [list(a.contorno) for a in getattr(pav, "aberturas", ()) if len(a.contorno) >= 3]
        for laje in pav.lajes:
            xs, ys = [p[0] for p in laje.contorno], [p[1] for p in laje.contorno]
            if any(min(xs) < sum(q[0] for q in f) / len(f) < max(xs) and min(ys) < sum(q[1] for q in f) / len(f)
                   < max(ys) for f in furos):
                zonas.setdefault(pav.nome, []).append((min(xs), min(ys), max(xs), max(ys)))
    return {"lajes": dt._lajes(projeto, e, {})[0], "escadas": dt._escadas(projeto, e)[0],
            "muros": dt._muros(projeto, e)[0], "zonas": zonas}


def _fora_das_zonas(doc, zonas, largura, folga_mm: float = 0.2):
    """Os choques (como `colisao_textos.colisoes`) de textos cujo centro fica fora das caixas das lajes com furo."""
    from estructo.aplicacoes.laje_desenho import N_ENCHIMENTO
    textos, linhas = ct.textos_e_linhas(doc, largura, (N_ENCHIMENTO,))
    folga = folga_mm * doc.escala / 1000.0
    rets = [(t, ct._encolher(r, folga)) for t, r in textos]

    def fora(r):
        x, y = sum(p[0] for p in r) / 4, sum(p[1] for p in r) / 4
        return not any(z[0] <= x <= z[2] and z[1] <= y <= z[3] for z in zonas)
    achados = []
    for i, (t1, r1) in enumerate(rets):
        for t2, r2 in rets[i + 1:]:
            if ct.ret_x_ret(r1, r2) and (fora(r1) or fora(r2)):
                achados.append(f"«{t1}» × «{t2}»")
        if fora(r1):
            achados += [f"«{t1}» × linha {a}–{b}" for a, b in linhas if ct.ret_x_segmento(r1, a, b)]
    return achados


@pytest.mark.parametrize("largura", LARGURAS)
def test_plantas_de_lajes_do_edificio_modelo_sem_texto_encostado(modelo, largura):
    from estructo.aplicacoes.laje_desenho import N_ENCHIMENTO
    docs = modelo["lajes"]
    assert len(docs) >= 9                     # positiva e negativa dos 4 pavimentos e a tela da nervurada
    achados = {}
    for d in docs:
        c = _fora_das_zonas(d, modelo["zonas"].get(d.nome.split(" - ")[0], []), LARGURAS[largura])
        assert len(c) <= len(ct.colisoes(d, largura=LARGURAS[largura], niveis_fora=(N_ENCHIMENTO,)))
        if c:
            achados[d.nome] = c
    assert achados == {}


def test_zonas_do_limite_conhecido_sao_so_as_duas_lajes_com_furo(modelo):
    """O limite conhecido não cresce: só a L4 do Térreo (abertura A1) e a L6 do Tipo (furo)."""
    assert {k: len(v) for k, v in modelo["zonas"].items()} == {"Térreo": 1, "Tipo": 1}


def test_plantas_sem_furo_sem_texto_encostado_nenhum(modelo):
    """Cobertura e Reservatório (sem furo) e a tela da nervurada: zero, sem exceção nenhuma."""
    from estructo.aplicacoes.laje_desenho import N_ENCHIMENTO
    docs = [d for d in modelo["lajes"] if not d.nome.startswith(("Térreo", "Tipo - Armadura p", "Tipo - Armadura n"))]
    assert len(docs) >= 5
    for d in docs:
        for largura in LARGURAS.values():
            assert ct.colisoes(d, largura=largura, niveis_fora=(N_ENCHIMENTO,)) == [], d.nome


@pytest.mark.parametrize("largura", LARGURAS)
@pytest.mark.parametrize("tipo", ["escadas", "muros"])
def test_escadas_e_muros_do_edificio_modelo_sem_texto_encostado(modelo, tipo, largura):
    docs = modelo[tipo]
    assert len(docs) >= 1
    assert {d.nome: c for d in docs if (c := ct.colisoes(d, largura=LARGURAS[largura]))} == {}


# ------------------------------------------------------------------------------------------- calculadoras
@pytest.mark.parametrize("kw", [dict(vao=4.2, h=0.15, vinculo_pe="engastado"), dict(vao=3.0, h=0.12),
                                dict(vao=5.5, h=0.18)])
def test_calculadora_de_escada_sem_texto_encostado(kw):
    """A escada de 3,0 m tinha o «SOBE» sobre a divisa do 1º degrau."""
    from estructo.aplicacoes import calculadoras_detalhe as cdet
    from estructo.aplicacoes import escada_lisa_calculo as ec
    doc = cdet.documento_escada(ec.calcular(ec.DadosEscadaLisa(**kw)))
    for largura in LARGURAS.values():
        assert ct.colisoes(doc, largura=largura) == []


@pytest.mark.parametrize("kw", [{}, dict(compativel_murocalc=False), dict(dente=False), dict(altura=3.0),
                                dict(altura=5.4, dente=False), dict(altura=6.5, dente=False)])
def test_detalhe_do_muro_sem_texto_encostado(kw):
    """O muro de 3 m tinha a chamada do estribo do dente («66 N7 ø 10 C/15») sobre as notas."""
    from estructo.aplicacoes import muro_desenho as md
    from tests.test_muro_p6c3 import _dados
    for doc in md.documentos(_dados(**kw)):
        for largura in LARGURAS.values():
            assert ct.colisoes(doc, largura=largura) == [], doc.nome


def test_calculadoras_de_muro_e_escada_sem_texto_encostado(qtbot):
    from estructo.fundacoes.muros import calculadora as cm
    from estructo_ui.janelas.calculadora_escada import CalculadoraEscada
    from estructo_ui.janelas.calculadora_muro import CalculadoraMuro
    docs = []
    for estacas in (False, True):
        c = CalculadoraMuro()
        qtbot.addWidget(c)
        if estacas:                         # muro sobre estacas (P.12b9)
            c.fundacao.setCurrentIndex(1)
            c.h.setValue(0.40)
            c.diametro_estaca.setValue(0.40)
            c.s_estaca.setValue(1.5)
            c.capacidade_estaca.setCurrentText(cm.CAPACIDADE_SONDAGEM)
        assert c.calcular()
        docs += c.documentos_do_detalhe()
    e = CalculadoraEscada()
    qtbot.addWidget(e)
    assert e.calcular()
    docs += e.documentos_do_detalhe()
    assert len(docs) >= 3
    for doc in docs:
        for largura in LARGURAS.values():
            assert ct.colisoes(doc, largura=largura) == [], doc.nome
