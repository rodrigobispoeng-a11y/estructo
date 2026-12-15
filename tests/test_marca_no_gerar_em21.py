"""EM.21 (14/12/2026, Eng. Rodrigo: «trabalhe nesses cortes de tempos até atingirmos as metas de desempenho avançada»;
«não deixe as frentes atuais paradas»): a planta de fôrmas desenhada pelo «Gerar detalhamento» já guarda a marca do
modelo (a do refazer da emissão, EM.19), e a 1ª emissão depois dele não a refaz se o modelo não mudou. A marca do
modelo não leva a revisão dos elementos (o comando que confirma o gerar dá revisão nova às cotas, com o mesmo conteúdo).

Oráculos: a marca gravada é a mesma que a emissão calcula para a vista da planta (então o refazer não chama a conta do
desenho), e some quando a planta não leva a marca (sem `planta.marca`, ou folha de locação, desenhada aqui sem ela).
"""
from __future__ import annotations

from estructo.desenho import emitir as emt
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import planta_folha as plf
from estructo.modelo.pranchas import CriteriosPranchas
from tests.test_emitir_p7l import _montado
from tests.test_planta_corte_na_folha_27_11 import _retangulo


def _gerar(com_marca=True):
    projeto, e, _s1 = _montado()
    pav = next(p for p in e.pavimentos if p.nome == "Tipo")

    def planta(pid, escala=None, locacao=""):
        return _retangulo(10000, 6000), escala or 50
    if com_marca:
        planta.marca = lambda: plf.entrada_do_modelo(projeto, e)
    r = gf.gerar(e, {"formas"}, [pav.id], CriteriosPranchas(), planta=planta,
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    e.folhas.extend(r.novas)
    from estructo.modelo import comandos as cm
    cm.aplicar(e, r.diferenca)
    return projeto, e


def _planta_e_vista(e):
    doc = next(d for d in e.documentos if plf.e_planta(d))
    v = next(x for x in e.vistas_folha if x.documento_id == doc.id)
    return doc, v, next(f for f in e.folhas if f.id == v.folha_id)


def test_planta_do_gerar_com_a_marca_da_emissao():
    projeto, e = _gerar()
    doc, v, folha = _planta_e_vista(e)
    chave = plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, v, folha)
    assert doc.aplicacao.get("entrada") == chave
    assert plf.refeito_com_a_marca(doc, chave)


def test_emissao_logo_depois_do_gerar_nao_refaz(monkeypatch):
    projeto, e = _gerar()
    doc, _v, folha = _planta_e_vista(e)
    chamadas = []
    monkeypatch.setattr(emt, "_DESENHO_DO_PROCESSO", lambda *a: chamadas.append(a) or _retangulo(1, 1))
    assert emt._refazer_aqui(projeto, e, folha, [doc.id], plf.entrada_do_modelo(projeto, e)) == []
    assert chamadas == []


def test_sem_marca_no_gerar_e_na_locacao():
    _projeto, e = _gerar(com_marca=False)
    doc, _v, _f = _planta_e_vista(e)
    assert "entrada" not in doc.aplicacao

    class Folha:
        locacao = "estacas"

    def planta(pid, escala=None, locacao=""):
        return None
    planta.marca = lambda: "m"
    alvo = plf.documento(plf.TIPO_PLANTA, "P", _retangulo(1000, 1000), 50, "x")
    gf._marcar_entrada(alvo, planta, Folha(), 50)
    assert "entrada" not in alvo.aplicacao
    Folha.locacao = ""
    gf._marcar_entrada(alvo, planta, Folha(), 50)
    assert alvo.aplicacao["entrada"]


def test_marca_sem_a_revisao_dos_elementos():
    projeto, e = _gerar()
    marca = plf.entrada_do_modelo(projeto, e)
    for pav in e.pavimentos:
        for viga in pav.vigas:
            viga.revisao += 7
    assert plf.entrada_do_modelo(projeto, e) == marca
    e.pavimentos[0].nome += " B"
    assert plf.entrada_do_modelo(projeto, e) != marca


def test_marca_da_planta_so_com_os_desenhos_do_pavimento():
    """O gerar lança as cotas automáticas pavimento a pavimento depois de desenhar as plantas dos anteriores, e ao
    confirmar apaga a chave `cota_auto` das cotas: a planta de um pavimento (que só desenha as cotas dele) guarda a
    marca do modelo sem os desenhos dos outros pavimentos e sem a chave; o modelo inteiro (cortes, notas) muda."""
    from estructo.modelo import DesenhoPlanta
    projeto, e = _gerar()
    tipo = next(p for p in e.pavimentos if p.nome == "Tipo")
    outro = next(p for p in e.pavimentos if p.id != tipo.id)
    doc, v, folha = _planta_e_vista(e)
    assert doc.pavimento_id == tipo.id
    marca = plf.entrada_do_modelo(projeto, e)
    chave = plf.chave_de_entrada(marca, doc, v, folha)
    assert plf.refeito_com_a_marca(doc, chave)
    # cota lançada noutro pavimento: a planta do Tipo segue valendo; a marca inteira muda
    outro.desenhos.append(DesenhoPlanta(tipo="Cota linear", pontos=[(0, 0), (1000, 0), (1000, 500)], cota_auto="k"))
    nova = plf.entrada_do_modelo(projeto, e)
    assert str(nova) != str(marca)
    assert plf.chave_de_entrada(nova, doc, v, folha) == chave
    # a chave da cota automática apagada (confirmar o gerar) não muda nada
    cota = DesenhoPlanta(tipo="Cota linear", pontos=[(0, 0), (2000, 0), (2000, 500)], cota_auto="faces|x")
    tipo.desenhos.append(cota)
    com_cota = plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, v, folha)
    assert com_cota != chave                                    # a cota do próprio pavimento muda a planta
    cota.cota_auto = ""
    assert plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, v, folha) == com_cota
    cota.pontos[1] = (2500, 0)
    assert plf.chave_de_entrada(plf.entrada_do_modelo(projeto, e), doc, v, folha) != com_cota
