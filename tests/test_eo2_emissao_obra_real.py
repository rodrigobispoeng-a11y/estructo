"""EO.2 (07/12/2026): erros graves achados na emissão da OBRA-3 pelo Estructo × entrega real."""
from __future__ import annotations

from estructo.modelo import Edificio, Pavimento
from estructo.pilares import armacao_modelo as am


def _edificio():
    e = Edificio(nome="E")
    e.pavimentos = [Pavimento(nome="TERREO", cota=0.0, pe_direito=0.0),
                    Pavimento(nome="SUPERIOR", cota=3.0, pe_direito=3.0),
                    Pavimento(nome="ATICO", cota=6.0, pe_direito=3.0)]
    return e


def test_nivel_do_lance_nunca_e_o_id_interno():
    """Achado F1: o pilar que morre abaixo do nível da planta (topo do lance a 5,0 m, ático a 6,0 m) levava o UUID do
    lance como nome do nível no desenho; agora leva o nome da planta do lance."""
    e = _edificio()
    atico = e.pavimentos[2]
    assert am._nivel(e, 3.0, e.pavimentos[1].id) == "SUPERIOR"          # na cota: a ocorrência
    assert am._nivel(e, 5.0, atico.id) == "ATICO"                       # fora da cota: o nome da planta
    assert am._nivel(e, 5.0, f"{atico.id}#1") == "ATICO"
    assert am._nivel(e, 5.0, "sem-planta") == "sem-planta"              # sem planta: o que veio (nada a inventar)


def test_planta_alta_fica_na_escala_da_vista_ocupando_o_pe_da_folha():
    """Achado C2/D1: a planta do Térreo da OBRA-3 (15,7 × 23,6 m com as cotas) saía em 1:75 «porque não coube em 1:50».
    Oráculo à mão (A1 841 × 594, critérios padrão): em 1:50 a planta tem 23 500/50 = 470 mm de altura; a moldura vai de
    y = 10 a 584 mm e, com 10 mm de afastamento, a planta cabe de 20 a 574 mm (554 mm); a faixa dos detalhes típicos
    ocupa o pé até y = 110 mm, e acima dela sobram 574 − 110 = 464 < 470 mm. Sem a faixa, 554 ≥ 470 mm. A faixa está
    vazia: a planta fica em 1:50 e ocupa o pé (como na entrega real)."""
    from estructo.desenho import folha as fl
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo
    _projeto, ed, pav, hist = _edificio()
    c = CriteriosPranchas()
    assert c.altura_detalhes_tipicos == 100.0
    r = gf.gerar(ed, {"formas"}, [pav.id], c, planta=lambda pid, n=None: (_retangulo(15000, 23500), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    ed.folhas.extend(r.novas)
    hist.executar(r.diferenca)
    folha = r.novas[0]
    docs = {d.id: d for d in ed.documentos}
    planta = next(v for v in fl.vistas_da_folha(ed, folha.id) if docs[v.documento_id].tipo == "planta_formas")
    assert planta.escala == 50
    assert folha.planta_no_pe
    assert "detalhes_tipicos" not in fl.papel_da_folha(folha, c).reservas
    assert not [x for x in r.resumo if "não coube" in x]
    assert not [x for x in fl.problemas_da_folha(ed, folha, c) if "Planta" in x]


def test_planta_que_cabe_mantem_a_faixa_dos_detalhes_tipicos():
    from estructo.desenho import gerar_folhas as gf
    from estructo.modelo.pranchas import CriteriosPranchas
    from tests.test_planta_corte_na_folha_27_11 import _edificio, _retangulo
    _projeto, ed, pav, hist = _edificio()
    r = gf.gerar(ed, {"formas"}, [pav.id], CriteriosPranchas(),
                 planta=lambda pid, n=None: (_retangulo(15000, 20000), 50),
                 corte=lambda pid: _retangulo(30000, 40000, "CORTE"))
    assert not r.novas[0].planta_no_pe


def test_laje_fora_do_escopo_leva_nao_detalhada_e_nao_impossivel():
    """Achado H1 (D-1330): na OBRA-3 as lajes L106, L111, L201, L301, L304, L309, L314 saíam «IMPOSSÍVEL DIMENSIONAR»
    só porque o contorno não é retangular («entra nesta versão») e a L107 pela borda livre («fica para a L.7c»): são
    limites do detalhamento automático, não do dimensionamento. A L103 (Md não cabe na nervura) continua impossível."""
    from types import SimpleNamespace

    from estructo.aplicacoes import laje_desenho as ld
    from estructo.desenho import documento as dd
    from estructo.desenho import tarja_igualado as tj
    q = [(0.0, 0.0), (4.0, 0.0), (4.0, 3.0), (0.0, 3.0)]
    pav = SimpleNamespace(lajes=[SimpleNamespace(id=i, contorno=q) for i in ("a", "b", "c")])
    docs = [dd.DocumentoDesenho(tipo="armadura_laje", nome=n, escala=50) for n in ("positiva", "negativa")]
    ld._tarjar_recusadas(docs, pav, [
        SimpleNamespace(laje_id="a", nome="L106", erro="L106: só a laje retangular alinhada aos eixos entra nesta versão"),
        SimpleNamespace(laje_id="b", nome="L107",
                        erro="L107: o lado x0 não está todo sobre uma viga (borda livre fica para a L.7c)"),
        SimpleNamespace(laje_id="c", nome="L103",
                        erro="negativo y0: Md = 13.85 kN·m por nervura não cabe na nervura (compressão embaixo)")])
    for doc in docs:
        assert doc.aplicacao["nao_detalhadas"] == ["L106", "L107"]
        assert doc.aplicacao["impossiveis"] == ["L103"]
        textos = [o.anotacao.texto for o in doc.objetos if o.anotacao is not None]
        assert textos.count(tj.TEXTO_NAO_DETALHADA) == 2 and textos.count(tj.TEXTO_IMPOSSIVEL) == 1
    assert tj.N_TARJA_NAO_DETALHADA in __import__("estructo.desenho.comandos_documento",
                                                   fromlist=["x"]).niveis_de_tarja()
