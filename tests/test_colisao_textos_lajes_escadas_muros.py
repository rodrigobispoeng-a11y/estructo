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

Nas plantas de lajes os textos de armadura podem sobrepor as linhas das vigas e dos pilares (Eng. Rodrigo,
08/12/2026): essas linhas (marcadas `viga_ou_pilar`) ficam fora; os furos, as aberturas e a borda livre contam.

O que o teste achou e foi corrigido (antes → depois, plantas do modelo, largura da Romans): 153 → 0 (negativo sobre a viga em uma linha que cabia em duas numa metade; chamadas e faixas só passavam
pelo resolvedor quando havia texto sobre texto; barra representativa sobre o título do pilar; título da viga começando
sobre a viga que chega no canto; reforço dos furos entre os tocos e o reforço da outra direção, agora mais longe
com linha de chamada, e o toco com a barra da ponta; largura do estribo de 2 ramos encostada no hexágono; «TELA» do detalhe de emenda nas
pontas dos traços da diagonal); escada curta com o «SOBE» sobre a divisa do 1º degrau; muro de 3 m com a chamada do
estribo do dente entrando nas notas."""
import pytest

from estructo.desenho import colisao_textos as ct
from estructo.desenho import documento as dd
from estructo.desenho.ferro_desenho import e_estribo as fd_e_estribo
from estructo.desenho.fonte_romans import largura_do_texto
from estructo.desenho.tarja_igualado import N_TARJA_IMPOSSIVEL, TEXTO_IMPOSSIVEL
from estructo.modelo.elementos import DesenhoPlanta

# D-1396: oráculos escritos com o %M1/%M2 antigo (0,90/0,05)
pytestmark = pytest.mark.usefixtures("faixas_d444", "plastificado_antes_d2239")   # D-2239: ponta antiga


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
def test_linha_de_viga_ou_pilar_fica_fora_so_quando_pedido():
    """O «N1» sobre a linha marcada `viga_ou_pilar` só deixa de contar com `sobre_vigas_e_pilares`."""
    from estructo.desenho.detalhes_tipicos import Primitiva
    viga = Primitiva("Linha", [(-1.0, 0.05), (3.0, 0.05)])
    viga.viga_ou_pilar = True
    doc = dd.DocumentoDesenho(tipo="armadura_laje", nome="t", escala=50, objetos=[
        dd.ObjetoDesenho(primitiva=viga),
        dd.ObjetoDesenho(anotacao=DesenhoPlanta(tipo="Texto", pontos=[(0.0, 0.0)], texto="N1", altura_texto=2.0))])
    assert ct.colisoes(doc) == ["«N1» × linha (-1.0, 0.05)–(3.0, 0.05)"]
    assert ct.colisoes(doc, sobre_vigas_e_pilares=True) == []


# ------------------------------------------------------------------------------------------- edifício-modelo
@pytest.fixture(scope="module")
def modelo():
    from estructo.aplicacoes import detalhar as dt
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    return {"lajes": dt._lajes(projeto, e, {})[0], "escadas": dt._escadas(projeto, e)[0],
            "muros": dt._muros(projeto, e)[0]}


@pytest.mark.parametrize("largura", LARGURAS)
def test_plantas_de_lajes_do_edificio_modelo_sem_texto_encostado(modelo, largura):
    """Todas as plantas, com os dois furos (L4 do Térreo, abertura A1; L6 do Tipo): zero, fora os textos que o Eng.
    Rodrigo quer no meio do ferro mesmo cruzados (22/12/2026): a chamada e a medida centradas podem ter uma LINHA por
    cima, nunca outro texto. O «V20» é o único título sem lugar: a barra N4 só sai da chamada da N8 na altura dele."""
    from estructo.aplicacoes.laje_desenho import N_ENCHIMENTO
    from estructo.desenho import ferro_desenho as fd

    def aceitas(d):
        centrados = {f"«{t.texto}» × linha" for o in d.objetos if getattr(o.ferro, "chamada_centrada", False)
                     for t in fd._textos_laje(o.ferro, d.escala / 1000.0)}
        return centrados | ({"«V20» × linha"} if d.nome == "Cobertura - Armadura positiva" else set())
    docs = modelo["lajes"]
    assert len(docs) >= 9                     # positiva e negativa dos 4 pavimentos e a tela da nervurada
    sobras = {d.nome: [c for c in ct.colisoes(d, largura=LARGURAS[largura], niveis_fora=(N_ENCHIMENTO,),
                                              sobre_vigas_e_pilares=True) if c.split(" (")[0] not in aceitas(d)]
              for d in docs}
    assert {nome: c for nome, c in sobras.items() if c} == {}


def test_barras_em_sequencia_nao_parecem_um_ferro_so(modelo):
    """Eng. Rodrigo (22/12/2026, Cobertura negativa, N5 e N7): «os ferros estão alinhados dando a impressão que é um único
    ferro com dois textos diferentes». Duas barras paralelas com as pontas a menos de 5 mm de papel (ou sobrepostas)
    ficam a pelo menos 8 mm uma da outra."""
    pares = 0
    for d in modelo["lajes"]:
        mm = d.escala / 1000.0
        retas = []
        for f in (o.ferro for o in d.objetos if getattr(o.ferro, "chamada_centrada", False)):
            if getattr(f, "por_nervura", False) or fd_e_estribo(f) or f.chamada_abaixo_mm is not None:   # reforço do furo
                continue
            a, b = max(zip(f.pontos, f.pontos[1:]), key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
            k = 0 if abs(a[0] - b[0]) > abs(a[1] - b[1]) else 1
            retas.append((k, a[1 - k], *sorted((a[k], b[k])), f.marca))
        for i, (k, v, lo, hi, m) in enumerate(retas):
            for k2, v2, lo2, hi2, m2 in retas[i + 1:]:
                if k == k2 and max(lo, lo2) - min(hi, hi2) < 5.0 * mm:
                    pares += 1
                    assert abs(v - v2) > 8.0 * mm - 1e-6, f"{d.nome}: N{m} e N{m2} na mesma linha"
    assert pares > 10


def test_so_vigas_e_pilares_ficam_fora(modelo):
    """O contorno dos furos e das aberturas continua contando: a marca `viga_ou_pilar` só vai nas vigas e nos
    pilares."""
    from estructo.aplicacoes.laje_desenho import N_FORMA, N_PILAR
    d = next(d for d in modelo["lajes"] if d.nome == "Tipo - Armadura positiva")
    marcadas = [o for o in d.objetos if o.primitiva is not None and getattr(o.primitiva, "viga_ou_pilar", False)]
    assert marcadas and all(o.nivel in (N_FORMA, N_PILAR) for o in marcadas)
    furo = [o for o in d.objetos if o.primitiva is not None and o.primitiva.tipo == "Polilinha"
            and o.nivel == N_FORMA and getattr(o.primitiva, "fechada", False)]
    assert furo and not any(getattr(o.primitiva, "viga_ou_pilar", False) for o in furo)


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
