"""PG.34 (Eng. Rodrigo, 11/12/2026): no processamento global, as plantas de lajes saem sem o arranjo fino dos textos
(marcadas na aplicação); «Otimizar textos das lajes» refaz as escolhidas com o arranjo completo, o mesmo desenho de
sempre; a planta otimizada não volta ao arranjo rápido num processamento novo; a emissão avisa."""
import copy

import pytest

from estructo.aplicacoes import detalhar as dt
from estructo.aplicacoes import laje_desenho as ld
from estructo.modelo import comandos as cm


@pytest.fixture(scope="module")
def modelo():
    from tools.exemplo_3d import projeto_exemplo
    projeto = projeto_exemplo()
    e = projeto.edificios[0]
    completo = dt._lajes(projeto, e, {})[0]
    with ld.textos_rapidos():
        rapido = dt._lajes(projeto, e, {})[0]
    return projeto, e, completo, rapido


def _mesmo(a, b) -> bool:
    """O mesmo desenho e o mesmo cálculo, sem os ids que cada geração sorteia."""
    from estructo.desenho import documento as dd
    da, db = dd.para_dict(a), dd.para_dict(b)
    return (all(dt._sem_ids(da[c]) == dt._sem_ids(db[c]) for c in dt.CAMPOS_DO_DESENHO if c != "aplicacao")
            and dt._calculo_pela_ordem(a) == dt._calculo_pela_ordem(b))


def _plantas(docs):
    """As plantas positiva e negativa (a tela da mesa da nervurada não passa pelo arranjo dos textos)."""
    return [d for d in docs if (d.aplicacao or {}).get("tipo") == ld.TIPO and "face" in d.aplicacao]


def test_rapido_marca_a_planta_e_muda_so_os_textos(modelo):
    _p, _e, completo, rapido = modelo
    assert [d.nome for d in completo] == [d.nome for d in rapido]
    assert _plantas(rapido) and all(ld.tem_textos_rapidos(d) for d in _plantas(rapido))
    assert not any(ld.tem_textos_rapidos(d) for d in completo)
    for a, b in zip(completo, rapido, strict=True):
        if ld.tem_textos_rapidos(b):
            # o cálculo é o mesmo: a aplicação só difere na marca
            assert dt._calculo_pela_ordem(a) == dt._calculo_pela_ordem(dt._sem_marca_rapida(b))
    # o arranjo fino mexe em alguma chamada (senão não haveria o que otimizar)
    assert any(not _mesmo(a, dt._sem_marca_rapida(b)) for a, b in zip(completo, rapido, strict=True)
               if ld.tem_textos_rapidos(b))


def _edificio_com(projeto, e, docs):
    ed = copy.deepcopy(e)
    res = dt.detalhar(projeto, ed, ("lajes",), docs=copy.deepcopy(docs))
    cm.aplicar(ed, res.diferenca)
    return ed


def test_otimizada_nao_volta_ao_arranjo_rapido(modelo):
    projeto, e, completo, rapido = modelo
    ed = _edificio_com(projeto, e, completo)
    res = dt.detalhar(projeto, ed, ("lajes",), docs=copy.deepcopy(rapido))
    nomes = {d.nome for d in _plantas(rapido)}
    assert nomes <= set(res.iguais) and not nomes & set(res.refeitos)
    # e a rápida vira a completa no Detalhar elementos (que é sempre completo)
    ed2 = _edificio_com(projeto, e, rapido)
    res2 = dt.detalhar(projeto, ed2, ("lajes",), docs=copy.deepcopy(completo))
    assert {d.nome for d in _plantas(rapido) if not dt.mesmo_desenho(
        d, next(c for c in completo if c.nome == d.nome))} <= set(res2.refeitos)


def test_otimizar_textos_lajes_da_o_desenho_completo(modelo):
    projeto, e, completo, rapido = modelo
    ed = _edificio_com(projeto, e, rapido)
    rapidas = dt.plantas_de_lajes_rapidas(ed)
    assert {d.nome for d in rapidas} == {d.nome for d in _plantas(rapido)}
    avisos = []
    res = dt.otimizar_textos_lajes(projeto, ed, {rapidas[0].id}, aviso=lambda *a: avisos.append(a))
    assert res.refeitos == [rapidas[0].nome] and avisos
    cm.aplicar(ed, res.diferenca)
    otimizada = next(d for d in ed.documentos if d.id == rapidas[0].id)
    assert not ld.tem_textos_rapidos(otimizada)
    assert _mesmo(otimizada, next(c for c in completo if c.nome == otimizada.nome))
    assert len(dt.plantas_de_lajes_rapidas(ed)) == len(rapidas) - 1


def test_planta_editada_nao_e_otimizada(modelo):
    from estructo.desenho import verificacao as vf
    projeto, e, _completo, rapido = modelo
    ed = _edificio_com(projeto, e, rapido)
    alvo = dt.plantas_de_lajes_rapidas(ed)[0]
    alvo.verificacao = vf.EDITADA
    res = dt.otimizar_textos_lajes(projeto, ed, {alvo.id})
    assert res.diferenca.vazia and any("editada" in a for a in res.avisos)


def test_emissao_avisa_planta_rapida_na_folha():
    from estructo.desenho import documento as dd
    from estructo.desenho.emitir import plantas_de_lajes_rapidas_na_folha
    from estructo.modelo import Edificio
    from estructo.modelo.emissao import VistaFolha
    ed = Edificio(nome="E")
    rap = dd.DocumentoDesenho(tipo="armadura_laje", nome="Tipo - Armadura positiva", escala=50)
    rap.aplicacao = {"tipo": ld.TIPO, ld.TEXTOS_RAPIDOS: True}
    ok = dd.DocumentoDesenho(tipo="armadura_laje", nome="Tipo - Armadura negativa", escala=50)
    ok.aplicacao = {"tipo": ld.TIPO}
    ed.documentos += [rap, ok]
    ed.vistas_folha += [VistaFolha(folha_id="F1", documento_id=rap.id), VistaFolha(folha_id="F1", documento_id=ok.id),
                        VistaFolha(folha_id="F2", documento_id=ok.id)]
    assert plantas_de_lajes_rapidas_na_folha(ed, "F1") == ["Tipo - Armadura positiva"]
    assert plantas_de_lajes_rapidas_na_folha(ed, "F2") == []


def test_criterio_padrao_deixa_o_arranjo_fino_para_o_detalhamento():
    from estructo import execucao_global as eg
    from estructo.modelo import Edificio, Obra, Projeto
    ed = Edificio(nome="E")
    assert eg._textos_das_lajes_no_global(Projeto(obra=Obra("O"), edificios=[ed]), ed) is False


def test_comando_da_ia_otimiza_as_plantas_rapidas(modelo):
    from estructo.aplicacao import catalogo as cat
    projeto, e, completo, rapido = modelo
    ed = _edificio_com(projeto, e, rapido)
    with cat.no_projeto(projeto):
        dif = cat.otimizar_textos_lajes(ed)
    assert len(dif.alterados) == len(_plantas(rapido))
    cm.aplicar(ed, dif)
    assert dt.plantas_de_lajes_rapidas(ed) == []
    with cat.no_projeto(projeto):
        assert cat.otimizar_textos_lajes(ed).vazia


def test_otimizar_com_as_grelhas_do_global_em_processos_da_o_mesmo(modelo):
    """GD.5/GD.6 (14/12/2026): com as grelhas do global e os pavimentos em processos de trabalho, o mesmo desenho do
    serial que resolve as grelhas de novo (a conta é a mesma, só não se repete)."""
    from estructo.vigas import processamento as vp
    projeto, e, completo, rapido = modelo
    ed = _edificio_com(projeto, e, rapido)
    pavs = {d.pavimento_id for d in dt.plantas_de_lajes_rapidas(ed)}
    assert len(pavs) > 1
    grelhas = {p: vp.resolver_grelha(projeto, ed, p) for p in pavs}
    serial = dt.otimizar_textos_lajes(projeto, ed)
    chamadas = []      # GD.8: `enquanto` roda uma vez, enquanto os processos trabalham
    paralelo = dt.otimizar_textos_lajes(projeto, ed, grelhas=grelhas, processos=2,
                                        enquanto=lambda: chamadas.append(1))
    assert chamadas == [1]
    assert serial.refeitos == paralelo.refeitos and serial.avisos == paralelo.avisos
    for a, b in zip(serial.diferenca.alterados, paralelo.diferenca.alterados, strict=True):
        assert a.id == b.id and _mesmo(a.depois, b.depois)
