"""MET.30b: criar vista e corte do modelo no editor das peças metálicas, e refazer a peça com o que foi editado à mão, sem tela.

Oráculos à mão, das medidas do galpão de exemplo (`capturar_met25.montar`): VM.1 é um W 310 × 38,7 (d = 310, bf = 165 mm) com chapa de topo de
16 mm e 165 × 340 em cada ponta; PM.3, um HP 250 × 62 (d = 246, bf = 256) com a base de 480 × 360 e a chapa ch1 (220 × 400, de 1425 a 1825 mm)
soldada na mesa, com furos a 100, 200 e 300 mm da borda de baixo dela."""
from __future__ import annotations

import copy
import re

import ezdxf
import numpy as np
import pytest

from estructo.aplicacoes import detalhar as dtl
from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes import metalica_refazer as mr
from estructo.aplicacoes import metalica_vistas_da_peca as vp
from estructo.desenho import comandos_documento as cd
from estructo.desenho import cotas_metalica as cm
from estructo.desenho import documento as dd
from estructo.desenho import ferramentas_documento as fd
from estructo.desenho import ferramentas_metalica as fm
from estructo.desenho import projecao_metalica as pj
from estructo.desenho import verificacao as vf

M = fm.PREFIXO


@pytest.fixture(scope="module")
def galpao():
    from tools.bench.capturar_met25 import montar
    p, e, _h, _v = montar()
    return p, e


@pytest.fixture(scope="module")
def folhas(galpao):
    p, e = galpao
    return {d.nome: d for d in md.documentos(e, p.criterios)[0]}


@pytest.fixture(scope="module")
def pecas(galpao, folhas):
    p, e = galpao
    return {n: vp.peca_do_documento(e, p.criterios, folhas[n]) for n in ("VM.1", "PM.3", "Chapa ch1")}


class Sessao:
    """O desenho aberto no editor: aplica as ferramentas e guarda as diferenças, como o histórico da tela."""

    def __init__(self, doc) -> None:
        self.original, self.doc, self.acoes = doc, copy.deepcopy(doc), []

    def fazer(self, dif) -> None:
        cd.aplicar(self.doc, dif)
        self.acoes.append(dif)
        assert not dd.validar(self.doc)

    def usar(self, nome: str, *cliques, **opcoes) -> list:
        f, antes = fd.nova(M + nome, nivel=fm.N_CHAPA, **opcoes), {o.id for o in self.doc.objetos}
        if hasattr(f, "preparar"):
            f.preparar(self.doc)
        for q in cliques:
            f.objetos_da_previa(self.doc, q or (0.0, 0.0))
            dif = f.concluir(self.doc) if q is None else f.clicar(self.doc, [], q)
            if dif is not None:
                self.fazer(dif)
        return [o for o in self.doc.objetos if o.id not in antes]

    def gravado(self):
        doc = copy.deepcopy(self.doc)
        doc.aplicacao["originais"] = mr.originais(self.original, doc, self.acoes)
        return doc

    def vista(self, nome: str) -> dict:
        return next(v for v in pj.projecoes(self.doc) if v["nome"] == nome)


def _textos(objetos) -> list[str]:
    return [o.anotacao.texto for o in objetos if o.anotacao is not None and o.anotacao.texto]


def _ch1(s: Sessao) -> tuple[list, list]:
    """(caixa da ch1 na vista «mesa 0», furos dela de baixo para cima, a coluna da esquerda antes)."""
    m = s.vista("mesa 0")["caixa"]
    c = max((x["caixa"] for x in s.doc.aplicacao["pecas_no_desenho"] if x["marca"] == "ch1" and m[0] - 1e-6 <= x["caixa"][0] and x["caixa"][2] <= m[2] + 1e-6),
            key=lambda q: q[2] - q[0])
    furos = {tuple(round(z, 5) for z in o.primitiva.pontos[0]) for o in s.doc.objetos if o.primitiva is not None and o.primitiva.tipo == "Círculo"}
    return c, sorted((q for q in furos if c[0] < q[0] < c[2] and c[1] < q[1] < c[3]), key=lambda q: (q[1], q[0]))


# --- criar corte ------------------------------------------------------------------------------------------------------------
def _corte_da_viga(folhas, pecas, para_o_comeco: bool = True, x: float = 0.1, **opcoes):
    s = Sessao(folhas["VM.1"])
    a = s.vista("alma")["caixa"]
    lado = (a[0] + x + (-0.05 if para_o_comeco else 0.05), (a[1] + a[3]) / 2)
    novos = s.usar("Criar corte", (a[0] + x, a[1] - 0.02), (a[0] + x, a[3] + 0.02), lado, (2.0, -2.0), peca=pecas["VM.1"], **{"escala": 5} | opcoes)
    return s, novos


def test_corte_transversal_fica_onde_se_clicou_e_cota_a_secao(folhas, pecas):
    s, novos = _corte_da_viga(folhas, pecas)
    c = s.doc.aplicacao["criadas"][-1]
    assert c["tipo"] == vp.CORTE and c["titulo"] == "CORTE B-B" and c["mae"] == "alma"              # a folha já tem o corte A
    assert np.asarray(c["ponto"])[0] == pytest.approx(100.0, abs=0.5)                               # 0,10 m da ponta da peça
    assert c["para"] == pytest.approx([1.0, 0.0, 0.0])                                              # quem olha para o começo está do lado do fim
    textos = _textos(novos)
    assert {"CORTE B-B", "165"} <= set(textos) and "ESCALA 1:5" not in textos and textos.count("B") == 2
    assert {"310", "15"} <= set(textos)                                                             # o perfil e a sobra da chapa: 15 + 310 + 15 = 340
    x0, y0, x1, y1 = s.vista(pj.CRIADA + c["id"])["caixa"]
    assert (x1 - x0, y1 - y0) == pytest.approx((0.165, 0.340), abs=1e-3)
    assert "tp1" in [x["marca"] for x in s.doc.aplicacao["pecas_no_desenho"] if x["caixa"][0] > 1.8]


def test_corte_criado_sai_do_tamanho_dos_da_folha(folhas, pecas):
    """MET.30d: sem escala pedida, o corte junto da chapa de topo repete o corte A da folha: a chapa de 165 × 340 mede o mesmo no papel."""
    for escala in (5, 10):
        s = Sessao(folhas["VM.1"])
        if escala != 5:
            s.fazer(ms.com_a_edicao(s.doc, escala))
        a = s.vista("alma")["caixa"]
        s.usar("Criar corte", (a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], a[1]), (2.0, -2.0), peca=pecas["VM.1"])
        da_folha, criado = s.vista("corte A"), s.vista(pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"])
        lados = [[v["caixa"][2] - v["caixa"][0], v["caixa"][3] - v["caixa"][1]] for v in (da_folha, criado)]
        assert lados[0] == pytest.approx(lados[1], abs=1e-4) and lados[1] == pytest.approx([0.165, 0.340], abs=1e-3)
        assert not any(t.startswith("ESCALA 1:") for t in _textos(s.doc.objetos))


def test_corte_acompanha_a_folha_que_muda_de_escala_ao_refazer(folhas, pecas):
    s, _n = _corte_da_viga(folhas, pecas)
    c, novo = s.doc.aplicacao["criadas"][-1], copy.deepcopy(s.doc)
    novo.escala = 10
    assert mr._na_escala(novo, pecas["VM.1"], c, 1.0, 5, 5)[0]["escala"] == 10


def test_ate_onde_o_corte_ve(folhas, pecas):
    """A chapa de topo vai de 0 a 16 mm: de um corte a 100, some se ele só vê 50 mm e aparece se vê 90."""
    def tem_chapa(profundidade: float) -> bool:
        s, _n = _corte_da_viga(folhas, pecas, profundidade=profundidade)
        return any(x["marca"] == "tp1" and x["caixa"][0] > 1.8 for x in s.doc.aplicacao["pecas_no_desenho"])
    assert not tem_chapa(50.0) and tem_chapa(90.0)
    assert not tem_chapa(-1.0)                                                                      # até o clique, a 50 mm da linha


def test_corte_na_outra_escala_amplia_so_a_peca(folhas, pecas):
    s = Sessao(folhas["PM.3"])
    c, _f = _ch1(s)
    y = (c[1] + c[3]) / 2 - 0.04
    novos = s.usar("Criar corte", (c[0] - 0.15, y), (c[2] + 0.15, y), (c[0], y - 0.05), (3.0, 3.0), peca=pecas["PM.3"], escala=5)
    v = s.vista(pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"])
    assert s.doc.escala == 10 and v["k"] == 2.0
    assert v["caixa"][2] - v["caixa"][0] == pytest.approx(2 * 0.480, abs=1e-3)                       # a base, vista embaixo do corte
    assert {"256", "246", "112", "57"} <= set(_textos(novos)) and "ESCALA 1:5" in _textos(novos)
    assert {o.anotacao.altura_texto for o in novos if o.anotacao is not None and re.fullmatch(r"\d+", o.anotacao.texto)} == {2.0}
    x0, y0 = v["caixa"][:2]                                                                          # a cota do editor mede a peça, não o papel
    cota = s.usar("Cota horizontal", (x0, y0), (v["caixa"][2], y0), None, (x0, y0 - 0.1))
    assert [cm.texto_da_cota(s.doc, o.anotacao) for o in cota] == ["480"]


def test_corte_longitudinal_interrompe_como_a_vista(folhas, pecas):
    s = Sessao(folhas["VM.1"])
    a = s.vista("alma")["caixa"]
    y = (a[1] + a[3]) / 2
    novos = s.usar("Criar corte", (a[0] - 0.02, y), (a[2] + 0.02, y), (a[0], y - 0.05), (2.0, -2.0), peca=pecas["VM.1"], escala=5)
    v = s.vista(pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"])
    assert v["caixa"][3] - v["caixa"][1] == pytest.approx(0.165, abs=1e-3)                           # olha-se para baixo: a largura
    assert v["caixa"][2] - v["caixa"][0] < 1.0                                                       # 5,99 m com o trecho liso interrompido
    p, q = (v["passos"][0], v["passos"][-1])
    assert q[1] - p[1] == pytest.approx(5989.5, abs=0.1) and "165" in _textos(novos)


def test_corte_da_chapa_mostra_a_espessura(folhas, pecas):
    s = Sessao(folhas["Chapa ch1"])
    c = pj.projecoes(s.doc)[0]["caixa"]
    y = (c[1] + c[3]) / 2 + 0.03
    novos = s.usar("Criar corte", (c[0] - 0.05, y), (c[2] + 0.05, y), (c[0], y - 0.05), (2.0, 2.0), peca=pecas["Chapa ch1"], escala=5)
    v = s.vista(pj.CRIADA + s.doc.aplicacao["criadas"][-1]["id"])
    medidas = sorted(((v["caixa"][2] - v["caixa"][0]) / v["k"], (v["caixa"][3] - v["caixa"][1]) / v["k"]))
    assert medidas == pytest.approx([0.0125, 0.400], abs=1e-4) and "12,5" in _textos(novos)


def test_recusas_do_corte(folhas, pecas):
    s = Sessao(folhas["VM.1"])
    with pytest.raises(cd.ComandoRecusado):
        s.usar("Criar corte", (50.0, 50.0), (51.0, 50.0), (50.0, 49.0), (0.0, 0.0), peca=pecas["VM.1"])  # longe de qualquer vista
    with pytest.raises(cd.ComandoRecusado, match="pelo projeto"):
        fd.nova(M + "Criar corte")
    assert dd.para_dict(s.doc) == dd.para_dict(folhas["VM.1"])


# --- criar e mover vista ----------------------------------------------------------------------------------------------------
def test_vista_de_tras_e_o_espelho_da_de_frente(folhas, pecas):
    s = Sessao(folhas["PM.3"])
    for k, olhar in enumerate(("Mesa da frente", "Mesa de trás")):
        s.usar("Criar vista", (4.0 + 2 * k, 0.0), peca=pecas["PM.3"], escala=10, olhar=olhar)
    a, b = (s.vista(pj.CRIADA + c["id"]) for c in s.doc.aplicacao["criadas"])
    assert a["direita"] == pytest.approx([-x for x in b["direita"]]) and a["cima"] == b["cima"] == [1.0, 0.0, 0.0]
    assert {c["titulo"] for c in s.doc.aplicacao["criadas"]} == {"VISTA MESA DA FRENTE", "VISTA MESA DE TRÁS"}


def test_perspectiva_e_a_escala_sugerida(folhas, pecas):
    s = Sessao(folhas["VM.1"])
    assert vp.escala_sugerida(pecas["VM.1"], "De cima", 5) == 5
    assert vp.escala_sugerida(pecas["VM.1"], "Isométrica SO", 5) == 20                                # 5989,5 / 20 = 299 mm de papel
    novos = s.usar("Criar vista", (2.0, -2.0), peca=pecas["VM.1"], escala=20, olhar="Isométrica SO")
    assert s.doc.aplicacao["criadas"][-1]["tipo"] == vp.PERSPECTIVA and len(novos) > 10
    with pytest.raises(cd.ComandoRecusado):
        vp.vista_inteira(pecas["VM.1"], "De lugar nenhum", 10)


def test_mover_vista_leva_o_que_e_dela(folhas):
    s = Sessao(folhas["PM.3"])
    c, furos = _ch1(s)
    cota = s.usar("Cota vertical", (c[0], c[1]), furos[0], None, (c[0] - 0.05, c[1]))[0]
    outra = {o.id: copy.deepcopy(o) for o in s.doc.objetos if pj.vista_do_objeto(s.doc).get(o.id) == "alma"}
    antes, m = list(cota.anotacao.pontos[0]), s.vista("mesa 0")["caixa"]
    s.usar("Mover vista", ((m[0] + m[2]) / 2, (m[1] + m[3]) / 2), ((m[0] + m[2]) / 2 - 1.0, (m[1] + m[3]) / 2 + 0.5))
    depois = next(o for o in s.doc.objetos if o.id == cota.id).anotacao.pontos[0]
    assert (depois[0] - antes[0], depois[1] - antes[1]) == pytest.approx((-1.0, 0.5))
    assert s.vista("mesa 0")["caixa"][0] == pytest.approx(m[0] - 1.0)
    assert outra                                             # MET.30f: a vinculada vai junto ao longo do pilar, e só
    for o in (o for o in s.doc.objetos if o.id in outra):
        for a, b in zip((outra[o.id].primitiva or outra[o.id].anotacao).pontos, (o.primitiva or o.anotacao).pontos):
            assert (b[0] - a[0], b[1] - a[1]) == pytest.approx((0.0, 0.5))


def test_criar_e_mover_se_desfazem(folhas, pecas):
    s, _n = _corte_da_viga(folhas, pecas)
    for dif in reversed(s.acoes):
        cd.aplicar(s.doc, dif.inversa())
    assert dd.para_dict(s.doc) == dd.para_dict(folhas["VM.1"])


def test_corte_criado_sai_no_dxf(tmp_path, folhas, pecas):
    from estructo.desenho import dxf_documento as dx
    s, _n = _corte_da_viga(folhas, pecas)
    dx.exportar(s.doc, tmp_path / "x.dxf")
    textos = [t.dxf.text if t.dxftype() == "TEXT" else t.text for t in ezdxf.readfile(tmp_path / "x.dxf").modelspace().query("TEXT MTEXT")]
    assert "CORTE B-B" in textos and textos.count("B") >= 2


# --- refazer do modelo --------------------------------------------------------------------------------------------------------
def _editada(folhas, pecas) -> tuple[Sessao, dict]:
    """PM.3 editada: cota e marca de furos na ch1, um corte por ela, uma corrente da folha apagada, um texto trocado e um corte da folha movido."""
    s = Sessao(folhas["PM.3"])
    c, furos = _ch1(s)
    ids = {}
    ids["cota"] = [o.id for o in s.usar("Cota vertical", (c[0], c[1]), furos[0], (c[0], c[3]), None, (c[0] - 0.05, c[1]))]
    ids["furos"] = [o.id for o in s.usar("Marca de furos", furos[1], (c[2] + 0.12, furos[1][1]))]
    ids["texto"] = [o.id for o in s.usar("Texto", (0.0, -0.5), texto="PINTAR DE CINZA")]
    y = (c[1] + c[3]) / 2 - 0.04
    s.usar("Criar corte", (c[0] - 0.1, y), (c[2] + 0.1, y), (c[0], y - 0.05), (3.0, 3.0), peca=pecas["PM.3"], escala=5)
    corrente = next(o for o in s.doc.objetos if o.conjunto.startswith(cm.COTA) and o.anotacao is not None and o.anotacao.texto == "6950")
    s.fazer(cd.apagar(s.doc, cm.grupo_de(s.doc, corrente.id)))
    aco = next(o for o in s.doc.objetos if o.anotacao is not None and "Aço A" in o.anotacao.texto)
    s.fazer(cd.editar_anotacao(s.doc, aco.id, texto="GALVANIZADO"))
    s.fazer(pj.mover_vista(s.doc, "corte A", 0.4, -0.2))
    return s, ids


@pytest.fixture(scope="module")
def editada(folhas, pecas):
    return _editada(folhas, pecas)


@pytest.fixture(scope="module")
def outro_modelo(galpao):
    """A ch1 e os parafusos dela 300 mm mais altos, e a chapa 50 mm maior em cima."""
    e = copy.deepcopy(galpao[1])
    for c in e.chapas_metalicas[:3]:
        c.origem, c.contorno = (c.origem[0], c.origem[1], c.origem[2] + 0.3), [(0, 0), (0.22, 0), (0.22, 0.45), (0, 0.45)]
    for q in e.parafusos_metalicos[:3]:
        q.lugares = [(float(x), float(y), float(z) + 0.3) for x, y, z in q.lugares]
    return e


def _refeito(e, criterios, doc):
    r, novo = mr.refazer(e, criterios, doc), copy.deepcopy(doc)
    cd.aplicar(novo, r.diferenca)
    assert not dd.validar(novo)
    volta = copy.deepcopy(novo)
    cd.aplicar(volta, r.diferenca.inversa())
    assert dd.para_dict(volta) == dd.para_dict(doc)
    return r, novo


@pytest.mark.parametrize("nome", ["VM.1", "PM.3", "Chapa ch1"])
def test_sem_mudar_o_modelo_nada_muda(galpao, folhas, nome):
    p, e = galpao
    r, novo = _refeito(e, p.criterios, folhas[nome])
    assert (r.igual, r.mudou, r.avisos, r.mantidas) == (True, False, [], 0)
    assert mr.mesmo_desenho(novo, folhas[nome])


def test_so_o_que_se_editou_vai_nos_originais(editada):
    s, _ids = editada
    originais = {x["anotacao"]["texto"] for x in s.gravado().aplicacao["originais"] if x["anotacao"]}
    assert "6950" in originais and any("Aço A" in t for t in originais)                      # como a folha os fez
    assert len(s.gravado().aplicacao["originais"]) < 10                                             # o corte só movido não entra


def test_editada_sem_mudar_o_modelo_sai_como_estava(galpao, editada):
    p, e = galpao
    doc = editada[0].gravado()
    r, novo = _refeito(e, p.criterios, doc)
    assert r.igual and not r.avisos and r.mantidas > 0
    assert mr.mesmo_desenho(novo, doc)


def test_a_mao_acompanha_a_chapa_que_mudou(galpao, editada, outro_modelo):
    p, _e = galpao
    s, ids = editada
    r, novo = _refeito(outro_modelo, p.criterios, s.gravado())
    assert r.mudou and not r.igual and not r.avisos
    por_id = {o.id: o for o in novo.objetos}
    assert [cm.texto_da_cota(novo, por_id[i].anotacao) for i in ids["cota"]] == ["100", "350"]       # antes 100 e 300; a chapa cresceu 50
    assert "6ø21" in [por_id[i].anotacao.texto for i in ids["furos"]]
    assert por_id[ids["texto"][0]].anotacao.texto == "PINTAR DE CINZA"
    n = Sessao(novo)
    c, furos = _ch1(n)
    assert por_id[ids["cota"][0]].anotacao.pontos[0][1] == pytest.approx(c[1], abs=1e-4)
    ponta = por_id[ids["furos"][0]].anotacao.pontos[0]                                               # a seta para na borda do furo de 21 mm
    assert tuple(ponta) == pytest.approx((furos[1][0] + 0.0105, furos[1][1]), abs=1e-4)
    textos = _textos(novo.objetos)
    assert "1725" in textos and "1425" not in textos                                                # a cota da folha até a chapa: 1425 + 300
    assert "GALVANIZADO" in textos and not any("Aço A" in t for t in textos)
    # apagada nesta vista, a corrente do comprimento total continua nas outras
    assert textos.count("6950") == _textos(s.doc.objetos).count("6950") == _textos(s.original.objetos).count("6950") - 1
    corte = novo.aplicacao["criadas"][-1]
    assert "CORTE D-D" in textos and corte["ponto"][0] == pytest.approx(s.doc.aplicacao["criadas"][-1]["ponto"][0] + 300.0, abs=60.0)
    velha, agora = s.vista("corte A")["caixa"], n.vista("corte A")["caixa"]
    assert agora[0] == pytest.approx(velha[0], abs=0.02) and novo.aplicacao["deslocadas"]["corte A"] == pytest.approx([0.4, -0.2])


def test_refazer_duas_vezes_da_o_mesmo(galpao, editada, outro_modelo):
    p, _e = galpao
    _r, uma = _refeito(outro_modelo, p.criterios, editada[0].gravado())
    r, duas = _refeito(outro_modelo, p.criterios, uma)
    assert r.igual and mr.mesmo_desenho(uma, duas)


def test_chapa_que_saiu_do_modelo_vira_aviso(galpao, editada):
    p, e = galpao
    sem = copy.deepcopy(e)
    del sem.chapas_metalicas[:3], sem.parafusos_metalicos[:3]
    r, novo = _refeito(sem, p.criterios, editada[0].gravado())
    assert any(a.startswith("saiu do modelo: ch1") for a in r.avisos)
    assert any("PM.1" in a for a in r.avisos)                                                        # sem a chapa ela é igual às PM.1
    assert "PINTAR DE CINZA" in _textos(novo.objetos) and "GALVANIZADO" in _textos(novo.objetos)


def test_escala_escolhida_fica(galpao, folhas):
    p, e = galpao
    s = Sessao(folhas["PM.3"])
    s.fazer(ms.com_a_edicao(s.doc, 20))
    assert not s.gravado().aplicacao["originais"]                                                   # os textos que andam com a escala não são edição
    r, novo = _refeito(e, p.criterios, s.gravado())
    assert novo.escala == 20 and r.igual


def test_peca_que_mudou_pede_para_refazer_antes_de_criar_vista(galpao, folhas, outro_modelo):
    p, e = galpao
    with pytest.raises(cd.ComandoRecusado, match="Refazer do modelo"):
        vp.peca_do_documento(outro_modelo, p.criterios, folhas["PM.3"])
    planta = next(d for d in folhas.values() if not vp.e_de_peca(d) and cm.da_metalica(d))
    for conta in (vp.peca_do_documento, mr.refazer):
        with pytest.raises(cd.ComandoRecusado, match="Vistas da prancha"):
            conta(e, p.criterios, planta)
    antigo = copy.deepcopy(folhas["PM.3"])
    del antigo.aplicacao["projecoes"]
    with pytest.raises(cd.ComandoRecusado, match="versão anterior"):
        mr.refazer(e, p.criterios, antigo)


# --- no projeto ---------------------------------------------------------------------------------------------------------------
def test_gravar_a_edicao_guarda_os_originais(galpao, folhas):
    """`alterar_detalhe` só com os objetos (a ponte da IA, por exemplo) também guarda o que a folha tinha feito."""
    e = copy.deepcopy(galpao[1])
    doc = copy.deepcopy(folhas["PM.3"])
    e.documentos.append(doc)
    novos = copy.deepcopy(doc.objetos)
    aco = next(o for o in novos if o.anotacao is not None and "Aço A" in o.anotacao.texto)
    era, aco.anotacao.texto = aco.anotacao.texto, "GALVANIZADO"
    depois = vf.alterar_detalhe(e, doc.id, objetos=novos).alterados[0].depois
    assert [x["anotacao"]["texto"] for x in depois.aplicacao["originais"]] == [era] and depois.verificacao == vf.EDITADA
    assert dtl.mesmo_calculo(depois, folhas["PM.3"])                                                 # a edição não marca ⚠


def test_desenho_de_antes_ganha_as_projecoes_ao_detalhar(galpao, folhas):
    p, e = galpao
    velho = copy.deepcopy(folhas["PM.3"])
    for chave in ("projecoes", "ancoras", "escala_gerada"):
        del velho.aplicacao[chave]
    assert dtl.mesmo_desenho(velho, folhas["PM.3"])                                                  # o desenho em si é o mesmo
    e2 = copy.deepcopy(e)
    e2.documentos.append(velho)
    r = dtl.detalhar(p, e2, docs=[copy.deepcopy(folhas["PM.3"])])
    assert r.refeitos == ["PM.3"] and r.diferenca.alterados[0].depois.aplicacao["ancoras"] == folhas["PM.3"].aplicacao["ancoras"]
    velho.verificacao = vf.EDITADA                                                                  # editado, não se toca
    assert not dtl.detalhar(p, e2, docs=[copy.deepcopy(folhas["PM.3"])]).refeitos


# --- achados da revisão ---------------------------------------------------------------------------------------------------------
def _caixa_criada(doc, n: int = -1) -> list[float]:
    x0, y0, x1, y1 = next(v["caixa"] for v in pj.projecoes(doc) if v["nome"] == pj.CRIADA + doc.aplicacao["criadas"][n]["id"])
    return [x1 - x0, y1 - y0]


@pytest.mark.parametrize("escala, titulo", [(10, "ESCALA 1:10"), (15, "ESCALA 1:15")])
def test_vista_criada_noutra_escala_do_desenho_volta_igual(galpao, folhas, pecas, escala, titulo):
    """VM.1 sai em 1:5: posta em 1:10, a seção de 165 × 340 criada nessa escala continua com esse tamanho ao refazer."""
    p, e = galpao
    s = Sessao(folhas["VM.1"])
    s.fazer(ms.com_a_edicao(s.doc, 10))
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=escala, olhar="Ponta do fim")
    antes = _caixa_criada(s.doc)
    assert antes == pytest.approx([0.165 * 10 / escala, 0.340 * 10 / escala], abs=1e-3) and titulo in _textos(s.doc.objetos)
    r, novo = _refeito(e, p.criterios, s.gravado())
    assert r.igual and _caixa_criada(novo) == pytest.approx(antes, abs=1e-5) and titulo in _textos(novo.objetos)


def test_mudar_a_escala_muda_o_titulo_da_vista_criada(galpao, folhas, pecas):
    p, e = galpao
    s = Sessao(folhas["VM.1"])                                                                       # 1:5
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=2, olhar="Ponta do fim")
    s.fazer(ms.com_a_edicao(s.doc, 10))                                                           # o desenho pela metade: 1:2 vira 1:4
    assert "ESCALA 1:4" in _textos(s.doc.objetos) and "ESCALA 1:2" not in _textos(s.doc.objetos)
    assert not s.gravado().aplicacao["originais"]
    r, novo = _refeito(e, p.criterios, s.gravado())
    assert r.igual and novo.aplicacao["criadas"][0]["escala"] == 4
    cd.aplicar(s.doc, s.acoes[-1].inversa())
    assert "ESCALA 1:2" in _textos(s.doc.objetos)


def _apagar(s: Sessao, nome: str) -> None:
    s.fazer(pj.com_as_vistas_vivas(s.doc, cd.apagar(s.doc, pj.objetos_da_vista(s.doc, nome))))


def test_vista_apagada_nao_mede_mais(galpao, folhas, pecas):
    """Uma vista em 1:2 apagada e outra em 1:1 no lugar dela: 0,50 m do desenho 1:5 são 100 mm da peça em 1:1 (k = 5)."""
    p, e = galpao
    s = Sessao(folhas["VM.1"])
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=2, olhar="Ponta do fim")
    com_ela = copy.deepcopy(s.doc)
    _apagar(s, pj.CRIADA + s.doc.aplicacao["criadas"][0]["id"])
    assert not s.doc.aplicacao["criadas"] and s.doc.aplicacao["projecoes"] == folhas["VM.1"].aplicacao["projecoes"]
    volta = copy.deepcopy(s.doc)
    cd.aplicar(volta, s.acoes[-1].inversa())
    assert dd.para_dict(volta) == dd.para_dict(com_ela)
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=1, olhar="Ponta do fim")
    x0, y0, x1, y1 = s.vista(pj.CRIADA + s.doc.aplicacao["criadas"][0]["id"])["caixa"]
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    cota = s.usar("Cota horizontal", (xm - 0.25, ym), (xm + 0.25, ym), None, (xm, ym + 0.1))
    assert [cm.texto_da_cota(s.doc, o.anotacao) for o in cota] == ["100"]
    r, _novo = _refeito(e, p.criterios, s.gravado())
    assert not r.avisos


def test_vista_da_folha_apagada_continua_fora(galpao, folhas, outro_modelo):
    p, _e = galpao
    s = Sessao(folhas["PM.3"])
    m = s.vista("mesa 2")["caixa"]
    _apagar(s, "mesa 2")
    assert s.vista("mesa 2")["apagada"] and pj.projecao_no_ponto(s.doc, ((m[0] + m[2]) / 2, (m[1] + m[3]) / 2)) is None
    r, novo = _refeito(outro_modelo, p.criterios, s.gravado())
    assert not r.avisos and not {o.id for o in novo.objetos} & set(pj.objetos_da_vista(novo, "mesa 2"))
    assert next(v for v in pj.projecoes(novo) if v["nome"] == "mesa 2")["apagada"]


def test_copia_da_corrente_da_folha_mede_de_novo(galpao, folhas, outro_modelo):
    p, _e = galpao
    s = Sessao(folhas["PM.3"])
    m = s.vista("mesa 0")
    ids = {i for i in pj.objetos_da_vista(s.doc, "mesa 0")}
    o = next(o for o in s.doc.objetos if o.id in ids and o.conjunto.startswith(cm.COTA + " ") and o.anotacao is not None and o.anotacao.texto == "1425")
    antes = {x.id for x in s.doc.objetos}
    s.fazer(cd.copiar(s.doc, cm.grupo_de(s.doc, o.id), 0.15, 0.0))
    copia = [x for x in s.doc.objetos if x.id not in antes]
    assert "1425" in _textos(copia) and m
    r, novo = _refeito(outro_modelo, p.criterios, s.gravado())
    cotas = [cm.texto_da_cota(novo, x.anotacao) for x in novo.objetos if x.anotacao is not None and x.anotacao.tipo.startswith("Cota")]
    assert "1725" in cotas and "1425" not in cotas + _textos(novo.objetos) and not r.avisos


def test_cota_da_folha_reescrita_a_mao_avisa_quando_o_numero_muda(galpao, folhas, outro_modelo):
    p, _e = galpao
    s = Sessao(folhas["PM.3"])
    o = next(o for o in s.doc.objetos if o.conjunto.startswith(cm.COTA + " ") and o.anotacao is not None and o.anotacao.texto == "1425")
    s.fazer(cd.editar_anotacao(s.doc, o.id, texto="1425 TIP"))
    r, novo = _refeito(outro_modelo, p.criterios, s.gravado())
    assert "1425 TIP" in _textos(novo.objetos)
    assert any("1425 TIP" in a and "agora diz 1725" in a for a in r.avisos)


def test_chapa_que_trocou_de_marca_e_achada_pelo_modelo(galpao, folhas):
    """Sem a chapa da ch2, a ch3 passa a se chamar ch2: o desenho da ch3 a segue, e o da ch2 é recusado, não vira o da outra."""
    p, e = galpao
    ch2, ch3 = (folhas[f"Chapa {m}"] for m in ("ch2", "ch3"))
    sem = copy.deepcopy(e)
    sem.chapas_metalicas = [c for c in sem.chapas_metalicas if c.id not in ch2.aplicacao["elementos"]]
    with pytest.raises(cd.ComandoRecusado, match="não existe mais"):
        mr.refazer(sem, p.criterios, ch2)
    r, novo = _refeito(sem, p.criterios, ch3)
    assert novo.aplicacao["marca"] == "ch2" and novo.aplicacao["elementos"] == ch3.aplicacao["elementos"]
    assert any("ch2" in a for a in r.avisos)


def test_corte_de_vista_apagada_continua(galpao, folhas, pecas):
    p, e = galpao
    s = Sessao(folhas["VM.1"])
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=5, olhar="De trás")
    de_tras = pj.CRIADA + s.doc.aplicacao["criadas"][0]["id"]
    a = s.vista(de_tras)["caixa"]
    s.usar("Criar corte", (a[0] + 0.1, a[1] - 0.02), (a[0] + 0.1, a[3] + 0.02), (a[0], a[1]), (5.0, -2.0), peca=pecas["VM.1"], escala=5)
    corte = copy.deepcopy(s.doc.aplicacao["criadas"][-1])
    _apagar(s, de_tras)
    r, novo = _refeito(e, p.criterios, s.gravado())
    assert not r.avisos and "CORTE B-B" in _textos(novo.objetos)
    assert {k: novo.aplicacao["criadas"][0][k] for k in ("para", "ponto", "limites")} == {k: corte[k] for k in ("para", "ponto", "limites")}


def test_sem_cotas_tambem_sai_sem_as_marcas(folhas, pecas):
    for olhar in ("De cima", "Ponta do fim"):
        s = Sessao(folhas["VM.1"])
        novos = s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=5, olhar=olhar, cotas=False)
        assert sorted(_textos(novos)) == ["ESCALA 1:5", f"VISTA {olhar.upper()}"]


def test_editado_com_a_escala_trocada_na_folha_refaz_nela(galpao, folhas, pecas):
    """MET.28b com MET.30b: VM.1 editada e com uma vista nova, posta em 1:20 pela folha, refaz em 1:20 com a edição e a vista."""
    p, e = galpao
    s = Sessao(folhas["VM.1"])                                                                       # 1:5
    s.usar("Criar vista", (3.0, -2.0), peca=pecas["VM.1"], escala=2, olhar="Ponta do fim")
    s.usar("Texto", (1.0, -1.0), texto="PINTAR DEPOIS")
    e = copy.copy(e)
    e.documentos = [s.gravado()]
    e.documentos[0].verificacao = vf.EDITADA
    dif = ms.trocar(e, p.criterios, e.documentos[0].id, 20)
    posto = next(a.depois for a in dif.alterados if a.id == e.documentos[0].id)
    assert posto.escala == 20 and posto.aplicacao[ms.ESCOLHIDA] == 20 and not posto.aplicacao["originais"]
    assert posto.aplicacao["criadas"][0]["escala"] == 8 and "ESCALA 1:8" in _textos(posto.objetos)
    r, novo = _refeito(e, p.criterios, posto)
    assert novo.escala == novo.aplicacao["escala_gerada"] == novo.aplicacao[ms.ESCOLHIDA] == 20 and not r.avisos
    assert "PINTAR DEPOIS" in _textos(novo.objetos) and "ESCALA 1:8" in _textos(novo.objetos)
    assert sum("Esc.: 1:20" in t for t in _textos(novo.objetos)) == 1
    assert _caixa_criada(novo) == pytest.approx(_caixa_criada(posto), abs=1e-5)
    assert mr.refazer(e, p.criterios, novo).igual


def test_escala_escolhida_da_chapa_vale_no_refazer(galpao, folhas):
    p, e = galpao
    doc = copy.deepcopy(folhas["Chapa ch1"])
    doc.aplicacao[ms.ESCOLHIDA] = 4
    novo, _peca = md.desenho_da_peca(e, p.criterios, doc)
    assert novo.escala == 4 and novo.aplicacao[ms.ESCOLHIDA] == 4
