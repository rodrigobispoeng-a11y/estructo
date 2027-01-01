"""MET.28b: a escala do desenho metálico trocada pelo projetista. Oráculos: no papel, a peça muda na razão das escalas (1:10 → 1:5, o dobro) e a
altura dos textos, a cabeça das setas e o afastamento das cotas ficam iguais; o conteúdo (medidas e marcas) é o mesmo."""
import copy
import math
from collections import Counter
from dataclasses import replace

import pytest

from estructo.aplicacoes import metalica_desenho as md
from estructo.aplicacoes import metalica_escala as ms
from estructo.aplicacoes.metalica_folha import N_FURO, N_MARCA
from estructo.desenho import documento as dd
from estructo.desenho import etapas_detalhamento as etapas
from estructo.desenho import folha as fl
from estructo.desenho import gerar_folhas as gf
from estructo.desenho import verificacao as vf
from estructo.modelo import Criterio
from estructo.modelo import comandos as cm
from estructo.modelo import vistas_desenho as vd
from tools.bench.capturar_met21b import galpao


@pytest.fixture(scope="module")
def pronta():
    p, e = galpao(contraventado=False)
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    return p


@pytest.fixture
def obra(pronta):
    p = copy.deepcopy(pronta)
    return p, p.edificios[0]


def _doc(e, nome):
    return next(d for d in e.documentos if d.nome == nome)


def _textos(d) -> Counter:
    return Counter(o.anotacao.texto for o in d.objetos if o.anotacao is not None)


def _alturas(d) -> Counter:
    return Counter((o.anotacao.texto.replace(f"1/{d.escala}", "1/N"), round(o.anotacao.altura_texto, 3)) for o in d.objetos if o.anotacao is not None and o.anotacao.texto)


def _setas(d) -> list:
    """Comprimento das cabeças de seta, em mm de papel."""
    return sorted(round(math.dist(o.primitiva.pontos[0], [sum(c) / 2 for c in zip(*o.primitiva.pontos[1:])]) * 1000 / d.escala, 2)
                  for o in d.objetos if o.nivel == N_MARCA and o.primitiva is not None and o.primitiva.fechada and len(o.primitiva.pontos) == 3)


def _furos(d) -> list:
    return sorted(round(o.primitiva.raio * 2000, 1) for o in d.objetos if o.nivel == N_FURO and o.primitiva is not None and o.primitiva.raio)


@pytest.mark.parametrize("nome, n", [("Detalhe 01", 5), ("Detalhe 01", 20), ("Base 01", 10), ("Detalhe 02", 8)])
def test_textos_cotas_e_setas_ficam_do_mesmo_tamanho_no_papel(obra, nome, n):
    p, e = obra
    antes = _doc(e, nome)
    novo = ms.na_escala(e, p.criterios, antes, n)
    assert novo.escala == n != antes.escala
    assert _alturas(novo) == _alturas(antes)
    assert set(_setas(novo)) == set(_setas(antes))
    assert _furos(novo) == _furos(antes)                      # a peça continua em medidas reais


def test_no_dobro_da_escala_o_desenho_cresce_menos_que_o_dobro(obra):
    """As peças dobram no papel; as cotas e os textos em volta, não."""
    p, e = obra
    antes = _doc(e, "Detalhe 01")
    novo = ms.na_escala(e, p.criterios, antes, 5)

    def papel(d):
        c = fl.caixa_ocupada(d)
        return (c[2] - c[0]) * 1000 / d.escala
    assert 1.1 < papel(novo) / papel(antes) < 2.0


@pytest.mark.parametrize("nome", ["Perspectiva 1", "Locação dos pilares", "Elevação do eixo A", "VM.1", "Chapa lt1"])
def test_os_outros_desenhos_tambem_trocam_de_escala(obra, nome):
    p, e = obra
    antes = next((d for d in e.documentos if d.nome == nome), None)
    if antes is None:
        pytest.fail(f"{nome} não está em {[d.nome for d in e.documentos]}")
    novo = ms.na_escala(e, p.criterios, antes, antes.escala + 7)
    assert novo.escala == antes.escala + 7 and novo.aplicacao[ms.ESCOLHIDA] == novo.escala
    assert {a for _t, a in _alturas(novo)} == {a for _t, a in _alturas(antes)}


def _nas_folhas(p, e):
    r = gf.gerar(e, ["metalicas"], criterios=p.criterios_pranchas)
    e.folhas += r.novas
    cm.aplicar(e, r.diferenca)


# AS.2z4: sem a base, que foi para a folha da locação, o quadro de nós fica ao lado do Detalhe 03, que em 1:5 pede 292 mm e acha 291 livres: em 1:6 cabe
@pytest.mark.parametrize("nome, n", [("Detalhe 01", 9), ("Detalhe 03", 6), ("Base 01", 10)])
def test_o_detalhe_ampliado_nao_sai_da_folha_nem_cobre_os_vizinhos(obra, nome, n):
    p, e = obra
    _nas_folhas(p, e)
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, nome).id, n, p.criterios_pranchas))
    v = next(x for x in e.vistas_folha if x.documento_id == _doc(e, nome).id)
    folha = next(f for f in e.folhas if f.id == v.folha_id)
    assert not fl.conflitos_da_folha(e, folha, p.criterios_pranchas)


def test_sem_lugar_na_folha_cheia_a_folha_avisa():
    """Com os detalhes dos contraventamentos na mesma folha, o ampliado não cabe: fica no centro dele e a folha acusa."""
    p, e = galpao()
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    _nas_folhas(p, e)
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 03").id, 3, p.criterios_pranchas))
    v = next(x for x in e.vistas_folha if x.documento_id == _doc(e, "Detalhe 03").id)
    folha = next(f for f in e.folhas if f.id == v.folha_id)
    assert any("Detalhe 03" in c for c in fl.conflitos_da_folha(e, folha, p.criterios_pranchas))


def test_copia_salva_com_outro_nome_nao_manda_no_tipico(obra):
    p, e = obra
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 01").id, 5))
    outro = copy.deepcopy(_doc(e, "Detalhe 01"))
    outro.id, outro.nome = dd._novo_id(), "Detalhe ampliado"
    e.documentos.append(outro)
    assert ms.na_escala(e, p.criterios, _doc(e, "Detalhe 01"), 20).escala == 20


def test_troca_na_folha_e_uma_acao_so_no_mesmo_centro(obra):
    p, e = obra
    _nas_folhas(p, e)
    d = _doc(e, "Detalhe 01")
    v = next(x for x in e.vistas_folha if x.documento_id == d.id)
    a, original = fl.caixa_no_papel(v, d), copy.deepcopy(d)
    dif = ms.trocar(e, p.criterios, d.id, 20, p.criterios_pranchas)
    cm.aplicar(e, dif)
    d, v = _doc(e, "Detalhe 01"), next(x for x in e.vistas_folha if x.documento_id == d.id)
    b = fl.caixa_no_papel(v, d)
    assert (d.escala, v.escala, d.verificacao) == (20, 20, vf.GERADA)
    assert (a[0] + a[2], a[1] + a[3]) == pytest.approx((b[0] + b[2], b[1] + b[3]), abs=1e-6)
    cm.reverter(e, dif)
    assert _doc(e, "Detalhe 01") == original


def test_a_escala_escolhida_fica_ao_gerar_de_novo(obra):
    p, e = obra
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 02").id, 5))
    assert not etapas.estrutura_metalica(p, e).diferenca.alterados                # nada mudou: a folha não fica desatualizada
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 02").id, 20))
    docs = {d.nome: d.escala for d in md.documentos(e, p.criterios)[0]}
    assert (docs["Detalhe 01"], docs["Detalhe 02"]) == (10, 20)


def test_a_escolha_acompanha_o_no_quando_o_numero_muda(obra):
    p, e = obra
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 02").id, 5))
    o = md.montar(e, p.criterios)
    o.ligacoes[0].numero, o.ligacoes[1].numero = 2, 1
    assert ms.escolhidas(e, o.ligacoes, o.bases) == {"Detalhe 01": 5}


def test_criterio_muda_todos_os_detalhes(obra):
    p, e = obra
    crit = [*p.criterios, Criterio("metalicas_detalhe_escala_ligacao", "5", "edifício", e.id), Criterio("metalicas_detalhe_escala_base", "10", "edifício", e.id)]
    docs = {d.nome: d.escala for d in md.documentos(e, crit)[0]}
    assert {n: x for n, x in docs.items() if n in ("Detalhe 01", "Detalhe 02", "Base 01")} == {"Detalhe 01": 5, "Detalhe 02": 5, "Base 01": 10}


def test_desenho_editado_guarda_a_edicao(obra):
    p, e = obra
    d = _doc(e, "Detalhe 01")
    nota = copy.deepcopy(next(o for o in d.objetos if o.anotacao is not None))
    nota.id, nota.anotacao.texto = dd._novo_id(), "NOTA DO PROJETISTA"
    cm.aplicar(e, vf.alterar_detalhe(e, d.id, objetos=[*d.objetos, nota]))
    cm.aplicar(e, ms.trocar(e, p.criterios, d.id, 5))
    d = _doc(e, "Detalhe 01")
    assert d.escala == 5 and "NOTA DO PROJETISTA" in _textos(d) and d.verificacao == vf.EDITADA
    assert _textos(d)["Escala: 1/5"] == 1 and not _textos(d)["Escala: 1/10"]


def test_vista_criada_guarda_a_escala_nela(obra):
    p, e = obra
    lugar = next(x for x in md.montar(e, p.criterios).lugares if x.tipo == vd.BASE)
    from estructo.aplicacoes import metalica_criadas as mk
    v = replace(mk.da_ligacao(lugar, "Base do canto"), emitir=True)
    cm.aplicar(e, cm.criar(e, v))
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Base do canto").id, 5))
    assert e.vistas_desenho[0].escala == 5 == _doc(e, "Base do canto").escala
    assert not etapas.estrutura_metalica(p, e).diferenca.alterados
    copia = copy.deepcopy(_doc(e, "Base do canto"))
    copia.id, copia.nome = dd._novo_id(), "Base do canto, cópia"
    e.documentos.append(copia)
    cm.aplicar(e, ms.trocar(e, p.criterios, copia.id, 2))                         # a cópia não muda a escala da vista
    assert (_doc(e, copia.nome).escala, e.vistas_desenho[0].escala) == (2, 5)


def test_quadros_e_listas_nao_tem_escala(obra):
    _p, e = obra
    sem = {d.nome for d in e.documentos if d.tipo == "estrutura_metalica" and not ms.tem_escala(d)}
    assert {"Quadro de nós", "Simbologia dos furos"} <= sem and not any(n.startswith(("Detalhe", "Base", "Chapa B", "VG")) for n in sem)


def test_desenho_que_saiu_do_modelo_e_recusado(obra):
    p, e = obra
    d = replace(_doc(e, "Detalhe 01"), nome="Detalhe 99", aplicacao={**_doc(e, "Detalhe 01").aplicacao, "item": "DET. 99"})
    assert ms.na_escala(e, p.criterios, d, 5) is None


@pytest.mark.parametrize("editado", [False, True])
def test_escala_fora_do_limite_do_arquivo_e_recusada(obra, editado):
    p, e = obra
    d = _doc(e, "Detalhe 01")
    d.verificacao = vf.EDITADA if editado else vf.GERADA
    for n in (0, 1500):
        with pytest.raises(cm.ComandoRecusado, match="1:1 a 1:1000"):
            ms.trocar(e, p.criterios, d.id, n)


def _vista(e, nome):
    return next(v for v in e.vistas_folha if v.documento_id == _doc(e, nome).id)


def test_criterio_leva_junto_a_vista_da_folha(obra):
    p, e = obra
    _nas_folhas(p, e)
    p.criterios = [*p.criterios, Criterio("metalicas_detalhe_escala_ligacao", "15", "edifício", e.id)]
    cm.aplicar(e, etapas.estrutura_metalica_nas_folhas(p, e).diferenca)
    assert {(_doc(e, n).escala, _vista(e, n).escala) for n in ("Detalhe 01", "Detalhe 02", "Detalhe 03")} == {(15, 15)}
    for f in e.folhas:
        assert not fl.conflitos_da_folha(e, f, p.criterios_pranchas)


def test_vista_segue_o_numero_que_passou_para_outro_no(obra):
    p, e = obra
    _nas_folhas(p, e)
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, "Detalhe 03").id, 5, p.criterios_pranchas))
    q = next(q for q in e.pavimentos if q.vigas)
    q.vigas.pop(2)
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    assert 5 in {d.escala for d in e.documentos if d.nome.startswith("Detalhe")}
    escalas = {d.id: d.escala for d in e.documentos}
    assert all(v.escala == escalas[v.documento_id] for v in e.vistas_folha)


def test_copia_salva_troca_de_escala_como_o_editado(obra):
    p, e = obra
    copia = copy.deepcopy(_doc(e, "Detalhe 01"))
    copia.id, copia.nome = dd._novo_id(), "Detalhe 01 ampliado"
    e.documentos.append(copia)
    cm.aplicar(e, ms.trocar(e, p.criterios, copia.id, 5))
    assert _doc(e, copia.nome).escala == 5 and _doc(e, "Detalhe 01").escala == 10
    assert ms.ESCOLHIDA not in _doc(e, copia.nome).aplicacao


def test_editado_e_refeito_pelo_calculo_fica_na_escala_escolhida(obra):
    from estructo.aplicacoes import detalhar as dt
    p, e = obra
    _nas_folhas(p, e)
    d = _doc(e, "Detalhe 01")
    cm.aplicar(e, vf.alterar_detalhe(e, d.id, objetos=d.objetos[1:]))
    cm.aplicar(e, ms.trocar(e, p.criterios, d.id, 5, p.criterios_pranchas))
    assert not etapas.estrutura_metalica(p, e).diferenca.alterados                # nem ganha a marca de desatualizado
    cm.aplicar(e, dt.refazer_pelo_calculo(p, e, d.id))
    assert (_doc(e, "Detalhe 01").escala, _vista(e, "Detalhe 01").escala, _doc(e, "Detalhe 01").verificacao) == (5, 5, vf.GERADA)


def test_recusar_refazer_na_folha_emitida_deixa_a_vista_como_estava(obra):
    from estructo.aplicacoes import detalhar as dt
    p, e = obra
    _nas_folhas(p, e)
    p.criterios = [*p.criterios, Criterio("metalicas_detalhe_escala_ligacao", "5", "edifício", e.id)]
    antes, d = copy.deepcopy(_vista(e, "Detalhe 01")), _doc(e, "Detalhe 01")
    cm.aplicar(e, dt.sem_refazer(dt.detalhar(p, e, ("metalicas",)), [d.id]).diferenca)
    assert _doc(e, "Detalhe 01").escala == 10 and _vista(e, "Detalhe 01") == antes
    assert (_doc(e, "Detalhe 02").escala, _vista(e, "Detalhe 02").escala) == (5, 5)


def test_o_nome_da_vista_traz_a_escala_nova(obra):
    p, e = obra
    _nas_folhas(p, e)
    v = _vista(e, "Detalhe 01")
    cm.aplicar(e, cm.alterar(e, v.id, nome="Detalhe 01 1:10"))
    cm.aplicar(e, ms.trocar(e, p.criterios, v.documento_id, 5, p.criterios_pranchas))
    assert _vista(e, "Detalhe 01").nome == "Detalhe 01 1:5"


def test_peca_simples_tem_a_escala_dela(obra):
    """MET.30: o desenho só do perfil troca de escala sem mudar o do conjunto, e o contrário."""
    p, e = obra
    marca = next(d.nome for d in e.documentos if d.aplicacao.get("tipo_peca", d.nome).startswith("V") and "marca" in d.aplicacao)
    simples = md.peca_simples(e, p.criterios, marca)
    e.documentos.append(simples)
    antes = _doc(e, marca).escala
    n = 15 if antes != 15 else 20
    cm.aplicar(e, ms.trocar(e, p.criterios, _doc(e, simples.nome).id, n))
    assert (_doc(e, simples.nome).escala, _doc(e, marca).escala) == (n, antes)
    assert _doc(e, simples.nome).aplicacao["peca_simples"]
    cm.aplicar(e, etapas.estrutura_metalica(p, e).diferenca)
    assert (_doc(e, simples.nome).escala, _doc(e, marca).escala) == (n, antes)
