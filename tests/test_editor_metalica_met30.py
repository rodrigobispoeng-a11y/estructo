"""MET.30: o editor de desenho das peças metálicas (cotas, solda, marcas, vista de detalhe e edição de linhas), sem tela.

Oráculos: as cotas que a folha escreve pela geometria da peça (a corrente lida de volta tem de dar os mesmos números) e contas à mão."""
from __future__ import annotations

import copy
import math

import ezdxf
import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_editor as me
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import simbolos_metalica as sm
from estructo.desenho.detalhes_tipicos import Primitiva

M = fm.PREFIXO


@pytest.fixture(scope="module")
def galpao():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    return p, e


@pytest.fixture(scope="module")
def folhas(galpao):
    p, e = galpao
    docs, _avisos = md.documentos(e, p.criterios)
    return {d.nome: d for d in docs}


def _vazio(escala=10, **aplicacao) -> dd.DocumentoDesenho:
    """Um desenho em branco com os níveis da metálica."""
    from estructo.aplicacoes.metalica_folha import APLICACAO, NIVEIS, TIPO
    return dd.DocumentoDesenho(tipo=TIPO, nome="X", escala=escala, niveis=[dd.NivelDesenho(n, x) for n, x in NIVEIS],
                               aplicacao={"tipo": APLICACAO, "marca": "VM.9", **aplicacao})


def _linha(doc, *pontos, nivel=fm.N_CHAPA) -> str:
    o = dd.ObjetoDesenho(nivel, Primitiva("Linha" if len(pontos) == 2 else "Polilinha", list(pontos)))
    doc.objetos.append(o)
    return o.id


def _usar(doc, nome, *cliques, enter_em=(), selecionados=(), **opcoes):
    """A ferramenta com os cliques dados (`None` é o Enter); devolve os objetos criados."""
    f = fd.nova(M + nome, nivel=fm.N_CHAPA, **opcoes)
    antes = {o.id for o in doc.objetos}
    for q in cliques:
        f.objetos_da_previa(doc, q or (0.0, 0.0))
        dif = f.concluir(doc) if q is None else f.clicar(doc, list(selecionados), q)
        if dif is not None:
            cd.aplicar(doc, dif)
    assert not dd.validar(doc)
    return [o for o in doc.objetos if o.id not in antes]


def _textos(doc, objetos) -> list[str]:
    return [cm.texto_da_cota(doc, o.anotacao) for o in objetos]


def test_corrente_da_folha_lida_de_volta_da_os_mesmos_numeros(folhas):
    vistas = 0
    for nome in ("PM.1", "PM.2", "PM.3", "VM.1"):
        doc = folhas[nome]
        for grupo in {o.conjunto for o in doc.objetos if o.conjunto.startswith(cm.COTA + " ")}:
            objetos = [o for o in doc.objetos if o.conjunto == grupo]
            escritos = [x for o in objetos if o.anotacao is not None and (x := o.anotacao.texto.replace(",", ".")).replace(".", "", 1).isdigit()]   # 32,5 na viga
            c = cm.corrente_de(doc, objetos[0].id)
            medidos = sorted(cm.distancia(doc, *x.anotacao.pontos[:2], x.anotacao.orientacao) for x in cm.trechos(c.pontos, c.direcao, c.posicao, c.nivel))
            assert medidos == pytest.approx(sorted(map(float, escritos)), abs=0.51), (nome, grupo)       # a folha arredonda ao mm
            vistas += 1
    assert vistas > 20


def test_cotas_retas_medem_em_mm_da_peca():
    doc = _vazio()
    pts = [(0.0, 0.0), (0.3, 0.1), (1.0, 0.4)]
    assert _textos(doc, _usar(doc, "Cota horizontal", *pts, None, (0.5, -0.2))) == ["300", "700"]
    assert _textos(doc, _usar(doc, "Cota vertical", *pts, None, (1.2, 0.2))) == ["100", "300"]
    assert _textos(doc, _usar(doc, "Cota ortogonal", *pts, None, (0.5, 0.9))) == ["300", "700"]
    assert _textos(doc, _usar(doc, "Cota ortogonal", *pts, None, (1.9, 0.2))) == ["100", "300"]
    assert _textos(doc, _usar(doc, "Cota livre", (0.0, 0.0), (0.3, 0.4), None, (0.0, 0.3))) == ["500"]
    assert _textos(doc, _usar(doc, "Cota paralela", (0, 0), (0.3, 0.4), (0.0, 0.0), (0.6, 0.8), None, (0.0, 0.5))) == ["1000"]
    assert _textos(doc, _usar(doc, "Cota perpendicular", (0, 0), (0.0, 1.0), (0.0, 0.0), (0.25, 0.8), None, (0.0, 1.5))) == ["250"]


def test_cota_da_vista_ampliada_e_da_interrompida_medem_a_peca():
    # a ampliada 4 vezes: 0,2 m no desenho são 50 mm na peça; a interrompida salta 1,5 m no trecho que não se desenha
    doc = _vazio(vistas=[{"caixa": [0, 0, 1, 1], "eixo": "", "k": 4.0, "passos": []},
                         {"caixa": [2, 0, 4, 1], "eixo": "x", "k": 1.0, "passos": [[2.0, 0.0], [3.0, 1000.0], [3.0, 2500.0], [4.0, 3500.0]]}])
    assert _textos(doc, _usar(doc, "Cota horizontal", (0.1, 0.1), (0.3, 0.1), None, (0.2, -0.1))) == ["50"]
    assert _textos(doc, _usar(doc, "Cota horizontal", (2.5, 0.1), (3.5, 0.1), None, (3.0, -0.1))) == ["2500"]


def test_cota_acumulada_angular_raio_diametro_e_marca_de_furos():
    doc = _vazio()
    novos = _usar(doc, "Cota acumulada", (0, 0), (0.1, 0), (0.35, 0), None, (0.2, 0.2))
    assert [o.anotacao.texto for o in novos if o.anotacao is not None] == ["0", "100", "350"]
    (a,) = _usar(doc, "Cota angular", (0, 0), (1, 0), (1, 1), (0.4, 0.15))
    assert cm.texto_da_cota(doc, a.anotacao).startswith("45")
    for x in (0.0, 0.1, 0.2, 2.0):                                  # três furos ø22 em fila e um longe, noutra peça
        doc.objetos.append(dd.ObjetoDesenho(fm.N_FURO, Primitiva("Círculo", [(x, 1.0)], raio=0.011)))
    assert _usar(doc, "Cota de diâmetro", (0.0, 1.011), (0.0, 1.3))[0].anotacao.texto == "ø22"
    assert _usar(doc, "Cota de raio", (0.0, 1.011), (0.0, 1.3))[0].anotacao.texto == "R11"
    assert _usar(doc, "Marca de furos", (0.1, 1.0), (0.1, 1.3))[0].anotacao.texto == "3ø22"


def test_adicionar_remover_mover_e_combinar_cotas():
    doc = _vazio()
    a = _usar(doc, "Cota horizontal", (0, 0), (0.5, 0), None, (0, -0.1))
    assert _textos(doc, _usar(doc, "Adicionar ponto à cota", (0.25, -0.1), (0.2, 0.0))) == ["200", "300"]
    assert _textos(doc, _usar(doc, "Remover ponto da cota", (0.25, -0.1), (0.21, 0.0))) == ["500"]
    movida = _usar(doc, "Mover linha de cota", (0.25, -0.1), (0.3, -0.4))
    assert movida[0].anotacao.pontos[2][1] == pytest.approx(-0.4)
    _usar(doc, "Cota horizontal", (0.5, 0), (0.9, 0), None, (0, -0.8))
    assert _textos(doc, _usar(doc, "Combinar cotas", (0.25, -0.4), (0.7, -0.8))) == ["500", "400"]
    assert a and len([o for o in doc.objetos if o.anotacao is not None]) == 2
    with pytest.raises(cd.ComandoRecusado):
        _usar(doc, "Remover ponto da cota", (5.0, 5.0))


def test_cota_da_folha_vira_editavel_ao_ganhar_um_ponto(folhas):
    doc = copy.deepcopy(folhas["VM.1"])
    o = next(o for o in doc.objetos if o.conjunto.startswith(cm.COTA + " "))
    c = cm.corrente_de(doc, o.id)
    meio = tuple((c.pontos[0][k] + c.pontos[1][k]) / 2 for k in (0, 1))
    antes = [cm.na_peca(cm.vista_no_ponto(doc, q), q) for q in c.pontos]
    cd.aplicar(doc, cm.com_o_ponto(doc, o.id, meio))
    novas = [x for x in doc.objetos if x.anotacao is not None and x.anotacao.modo_cota == cm.MODO]
    assert len(novas) == len(c.pontos) and not any(x.id in c.ids for x in doc.objetos)
    total = sum(float(t.replace(",", ".")) for t in _textos(doc, novas))
    assert total == pytest.approx(math.dist(antes[0], antes[-1]), abs=len(novas))


def test_solda_pela_janela_e_pela_peca_do_modelo(folhas):
    doc = copy.deepcopy(folhas["PM.3"])
    peca = next(x for x in doc.aplicacao["pecas_no_desenho"] if x.get("solda"))
    x0, y0, x1, y1 = peca["caixa"]
    (o,) = _usar(doc, "Símbolo de solda", ((x0 + x1) / 2, (y0 + y1) / 2), (x1 + 0.3, y1 + 0.2))
    assert o.nivel == fm.N_SOLDA and o.anotacao.conteudo["abaixo"]["tipo"] == "Filete" and o.anotacao.conteudo["contorno"]
    espec = sm.solda(sm.lado("Meio V (bisel)", angulo="45°", raiz="3"), sm.lado("Filete", tamanho="6", comprimento="50", passo="150"), obra=True, cauda="E70XX")
    (o,) = _usar(doc, "Símbolo de solda", (0.0, 0.0), (0.2, 0.2), espec=espec)
    p = cm.partes(doc, o.anotacao)
    assert {"6", "50-150", "45°", "3", "E70XX"} <= {t[0] for t in p.textos}
    altura = {t[0]: t[1][1] for t in p.textos}
    assert altura["6"] > 0.2 > altura["45°"]                         # AWS A2.4: o outro lado em cima da linha, o da seta embaixo
    with pytest.raises(cd.ComandoRecusado):
        _usar(_vazio(), "Símbolo de solda", (9.0, 9.0), (9.5, 9.5))
    with pytest.raises(cd.ComandoRecusado):
        cd.editar_anotacao(doc, o.id, conteudo=sm.solda())


def test_marcas_notas_e_marcar_todas(folhas):
    doc = copy.deepcopy(folhas["PM.3"])
    assert me.pecas(doc) and all(x["marcada"] for x in me.pecas(doc) if x["marca"].startswith("ch"))      # a folha já marca as chapas soldadas
    doc.objetos = [o for o in doc.objetos if not o.conjunto.startswith(cm.MARCA)]
    faltam = [x["marca"] for x in me.pecas(doc) if not x["marcada"]]
    cd.aplicar(doc, me.marcar_todas(doc))
    assert not dd.validar(doc) and faltam and all(x["marcada"] for x in me.pecas(doc))
    marcas = [o for o in doc.objetos if o.anotacao is not None and o.anotacao.tipo == "Marca"]
    assert sorted(o.anotacao.texto for o in marcas) == sorted(faltam)
    caixas = [me.caixa_da_marca(o.anotacao, doc.escala / 1000) for o in marcas]
    assert not any(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3] for i, a in enumerate(caixas) for b in caixas[:i])
    with pytest.raises(cd.ComandoRecusado):
        me.marcar_todas(doc)
    marcas[0].anotacao.pontos[1] = (marcas[0].anotacao.pontos[0][0] + 3.0, marcas[0].anotacao.pontos[0][1])      # longe da peça
    cd.aplicar(doc, me.arrumar_marcas(doc, [marcas[0].id]))
    d = next(o for o in doc.objetos if o.id == marcas[0].id).anotacao
    assert math.dist(*d.pontos) < 0.03 * doc.escala
    x = next(q for q in doc.aplicacao["pecas_no_desenho"] if q["marca"] == faltam[0])["caixa"]
    c = ((x[0] + x[2]) / 2, (x[1] + x[3]) / 2)
    (n,) = _usar(doc, "Nota associativa", c, (c[0] + 0.5, c[1] + 0.5), texto="<marca> no <conjunto>, <quantidade> peças")
    assert n.anotacao.texto == f"{fm.peca_no_ponto(doc, c)['marca']} no PM.3, {doc.aplicacao['quantidade']} peças"


def test_chamada_da_folha_vira_marca_editavel(folhas):
    doc = copy.deepcopy(folhas["PM.3"])
    o = next(o for o in doc.objetos if o.conjunto.startswith(cm.MARCA) and o.anotacao is not None and o.anotacao.texto.startswith("ch"))
    dif = fm.marca_editavel(doc, o.id)
    cd.aplicar(doc, dif)
    (nova,) = [e.objeto for e in dif.criados]
    assert nova.anotacao.tipo == "Marca" and nova.anotacao.texto.startswith("ch") and not dd.validar(doc)


def test_cortes_detalhe_revisao_nivel_e_letra_seguinte():
    doc = _vazio()
    corte = _usar(doc, "Marca de corte", (0, 0), (0, 1), (1, 0.5))
    assert [o.anotacao.texto for o in corte if o.anotacao is not None and o.anotacao.tipo == "Marca"] == ["A", "A"]
    detalhe = _usar(doc, "Marca de detalhe", (0, 0), (0.1, 0), (0.3, 0.3))
    assert detalhe[1].anotacao.texto == "B" and detalhe[0].primitiva.raio == pytest.approx(0.1)
    rev = _usar(doc, "Revisão", (0, 0), (0.5, 0.3), texto="2")
    assert [o.anotacao.tipo for o in rev] == ["Nuvem", "Marca"] and rev[1].anotacao.texto == "2"
    assert _usar(doc, "Nível", (0.2, 0.2), texto="+3,20")[0].anotacao.conteudo["moldura"] == "Nível"
    assert _usar(doc, "Texto com linha", (0, 0), (0.2, 0.2), texto="FACEAR", moldura="Retangular")[0].anotacao.texto == "FACEAR"
    with pytest.raises(cd.ComandoRecusado):
        fd.nova(M + "Texto", texto=" ")


def test_vista_de_detalhe_amplia_e_cota_na_medida_da_peca():
    doc = _vazio()
    _linha(doc, (-1.0, 0.0), (1.0, 0.0))
    doc.objetos.append(dd.ObjetoDesenho(fm.N_FURO, Primitiva("Círculo", [(0.03, 0.02)], raio=0.011)))
    novos = _usar(doc, "Vista de detalhe", (0, 0), (0.1, 0), (3.0, 0.0), fator=4)
    (reta,) = [o.primitiva for o in novos if o.primitiva is not None and o.primitiva.tipo == "Linha"]
    assert sorted(x for x, _y in reta.pontos) == pytest.approx([2.6, 3.4], abs=1e-3)               # os 0,2 m do círculo vezes 4
    furo = next(o.primitiva for o in novos if o.nivel == fm.N_FURO)
    assert furo.pontos[0] == pytest.approx((3.12, 0.08)) and furo.raio == pytest.approx(0.044)
    assert {"DETALHE A", "ESCALA 1:2,5"} <= {o.anotacao.texto for o in novos if o.anotacao is not None}
    assert _textos(doc, _usar(doc, "Cota horizontal", (2.6, 0.0), (3.12, 0.08), None, (3.0, -0.3))) == ["130"]
    assert _usar(doc, "Marca de furos", (3.12, 0.08), (3.3, 0.3))[0].anotacao.texto == "1ø22"


def _extremos(objetos) -> list:
    return sorted(tuple(round(c, 6) for q in sorted(o.primitiva.pontos) for c in q) for o in objetos)


def test_edicao_de_linhas():
    doc = _vazio()
    _linha(doc, (0, 0), (3, 0))
    _linha(doc, (1, -1), (1, 1))
    _linha(doc, (2, -1), (2, 1))
    assert _extremos(_usar(doc, "Aparar", (1.5, 0.0))) == [(0, 0, 1, 0), (2, 0, 3, 0)]
    doc = _vazio()
    _linha(doc, (0, 0), (0.5, 0))
    _linha(doc, (1, -1), (1, 1))
    assert _extremos(_usar(doc, "Prolongar", (0.45, 0.0))) == [(0, 0, 1, 0)]
    assert _extremos(_usar(doc, "Quebrar linha", (0.25, 0.0))) == [(0, 0, 0.25, 0), (0.25, 0, 1, 0)]
    assert len(_usar(doc, "Dividir linha", (1.0, 0.7), partes=4)) == 4
    assert _extremos(_usar(doc, "Cópia paralela", (0.1, 0.0), (0.1, 0.4), distancia=50)) == [(0, 0.05, 0.25, 0.05)]
    doc = _vazio()
    _linha(doc, (0, 0), (1, 0))
    _linha(doc, (1.2, 0.2), (1.2, 1))
    novos = _usar(doc, "Arredondar canto", (0.5, 0.0), (1.2, 0.6), raio=100)
    (arco,) = [o.primitiva for o in novos if o.primitiva.tipo == "Arco"]
    assert arco.pontos[0] == pytest.approx((1.1, 0.1)) and arco.raio == pytest.approx(0.1) and arco.varredura == pytest.approx(math.pi / 2)
    assert _extremos(o for o in novos if o.primitiva.tipo == "Linha") == [(0, 0, 1.1, 0), (1.2, 0.1, 1.2, 1)]


def test_o_que_o_editor_desenha_sai_no_dxf(tmp_path, folhas):
    from estructo.desenho import dxf_documento as dx
    doc = copy.deepcopy(folhas["PM.1"])
    espec = sm.solda(sm.lado("Filete", tamanho="7"), contorno=True, obra=True)
    _usar(doc, "Símbolo de solda", (0.0, 0.0), (0.2, 0.2), espec=espec)
    _usar(doc, "Texto", (0.5, 0.5), texto="VER NOTA 3", moldura="Hexágono")
    _usar(doc, "Cota horizontal", (9.0, 9.0), (9.123, 9.0), None, (9.0, 9.5))
    caminho = tmp_path / "x.dxf"
    dx.exportar(doc, caminho)
    textos = {t.dxf.text if t.dxftype() == "TEXT" else t.text for t in ezdxf.readfile(caminho).modelspace().query("TEXT MTEXT")}
    assert {"7", "VER NOTA 3", "123"} <= textos


def test_peca_simples_do_conjunto(galpao, folhas):
    p, e = galpao
    inteiro, so = folhas["PM.3"], md.peca_simples(e, p.criterios, "PM.3")
    assert so.nome == "Perfil pm2" and so.aplicacao["peca_simples"] and 0 < so.aplicacao["peso"] < inteiro.aplicacao["peso"]
    assert not any((o.anotacao is not None and o.anotacao.texto.startswith("ch")) for o in so.objetos)
    assert md.peca_simples(e, p.criterios, "ZZ") is None
    e2 = copy.deepcopy(e)
    assert "Perfil pm2" not in folhas
    e2.documentos.append(so)
    assert "Perfil pm2" in {d.nome for d in md.documentos(e2, p.criterios)[0]}


def test_as_47_ferramentas_da_metalica():
    assert sum(n.startswith(M) for n in fd.FERRAMENTAS) == 47
