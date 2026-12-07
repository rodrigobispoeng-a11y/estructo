"""Regra do Eng. Rodrigo (07/12/2026 13h48 Cuiabá): a única forma de mudar o formato da laje é mover as vigas, os
pilares e os fechamentos de bordo. O Estender que soltaria um lado apoiado da laje deixa a laje como estava (recusa se
só ela mudaria); o Mover da laje sozinha recusa também quando a laje não tem a lista `vigas_contorno` (importada ou
lançada sem ela) e as vigas em volta a apoiam. Oráculos: coordenadas à mão."""
import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.contorno_lajes import apoios_da_laje, lados_soltos, _faixas_laterais
from estructo.modelo.elementos import DesenhoPlanta, LancePilar, Laje, Pilar, Viga


def _edificio(com_lista: bool = False):
    """Painel 5 × 4 m: V1 (y = 0), V2 (x = 5), V3 (y = 4) e V4 (x = 0), pilares nos cantos; L1 pelos eixos."""
    pav = Pavimento(nome="Tipo", cota=3.0)
    cantos = [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]
    pilares = [Pilar(nome=f"P{k + 1}", x=x, y=y, lances=[LancePilar(pavimento_id=pav.id, b=0.2, h=0.2)])
               for k, (x, y) in enumerate(cantos)]
    vigas = [Viga(nome=f"V{k + 1}", pontos=[cantos[k], cantos[(k + 1) % 4]], b=0.15, h=0.5) for k in range(4)]
    laje = Laje(nome="L1", contorno=list(cantos), espessura=0.12,
                vigas_contorno=[v.id for v in vigas] if com_lista else [])
    marca = DesenhoPlanta(tipo="Inclinação", pontos=[(1.0, 2.0), (2.0, 0.1)])
    pav.vigas += vigas
    pav.lajes.append(laje)
    pav.desenhos.append(marca)
    return Edificio(nome="E", pilares=pilares, pavimentos=[pav]), pav, pilares, vigas, laje, marca


def _plano(pontos):
    return [c for p in pontos for c in p]


def test_apoios_e_lados_soltos_pela_geometria():
    """Sem a lista, os apoios vêm da geometria: os quatro lados ficam nos eixos das vigas (b = 15 cm) → V1..V4.
    Subir só o lado de baixo 1 m ((0; 0)–(5; 0) → (0; 1)–(5; 1)) com as vigas paradas: o lado 0 sai da faixa da V1
    (1 m > 7,5 cm + 2 cm de folga) → solto; os lados 1 e 3 encurtam (3 m) e continuam inteiros nas V2 e V4."""
    ed, pav, _, vigas, laje, _ = _edificio()
    assert apoios_da_laje(laje, pav.vigas, pav.bordos) == [v.id for v in vigas]
    faixas = _faixas_laterais(pav.vigas, pav.bordos)
    depois = [(0.0, 1.0), (5.0, 1.0), (5.0, 4.0), (0.0, 4.0)]
    assert lados_soltos(laje.contorno, depois, faixas, faixas) == [0]
    # a V1 subindo junto (eixo em y = 1): nada solto
    faixas_v1 = _faixas_laterais([Viga(nome="V1", pontos=[(0.0, 1.0), (5.0, 1.0)], b=0.15), *vigas[1:]], [])
    assert lados_soltos(laje.contorno, depois, faixas, faixas_v1) == []


def test_estender_so_a_borda_da_laje_recusa():
    """Caso da captura (L2 do Tipo arrastada 1 m acima da V2): caixa x ∈ [−0,3; 5,3], y ∈ [−0,05; 0,05], seleção só
    com a laje: os cantos (0; 0) e (5; 0) subiriam 1 m e a V1 ficaria em y = 0 → recusa; o modelo não muda."""
    ed, pav, pilares, vigas, laje, _ = _edificio()
    with pytest.raises(cm.ComandoRecusado, match="L1: o formato da laje só muda movendo as vigas"):
        cm.estender(ed, [laje.id], (-0.3, -0.05, 5.3, 0.05), 0.0, 1.0, pav.id)
    assert laje.contorno == [(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)]


def test_estender_com_outros_elementos_deixa_a_laje():
    """Caixa x ∈ [−0,3; 5,3], y ∈ [−0,05; 0,15] com a marca de inclinação na seleção: a ponta (2; 0,1) da marca anda
    para (2; 1,1); a laje fica como estava (a V1 não anda), sem recusar o comando."""
    ed, pav, pilares, vigas, laje, marca = _edificio()
    dif = cm.estender(ed, [laje.id, marca.id], (-0.3, -0.05, 5.3, 0.15), 0.0, 1.0, pav.id)
    assert {e.id for e in dif.alterados} == {marca.id}
    assert _plano(dif.alterados[0].depois.pontos) == pytest.approx(_plano([(1.0, 2.0), (2.0, 1.1)]))


def test_estender_com_os_apoios_leva_a_laje():
    """Caixa x ∈ [−0,3; 5,3], y ∈ [−0,3; 0,3] cruzando P1, P2 e a V1, seleção com todos: P1 (0; 0) → (0; 1),
    P2 (5; 0) → (5; 1), V1 inteira para y = 1, as pontas de baixo de V2 e V4 (nos pilares) vão junto, e a laje sobe o
    lado de baixo: (0; 1), (5; 1), (5; 4), (0; 4)."""
    ed, pav, pilares, vigas, laje, _ = _edificio()
    ids = [pilares[0].id, pilares[1].id, vigas[0].id, laje.id]
    dif = cm.estender(ed, ids, (-0.3, -0.3, 5.3, 0.3), 0.0, 1.0, pav.id)
    novo = next(e.depois for e in dif.alterados if e.id == laje.id)
    assert _plano(novo.contorno) == pytest.approx(_plano([(0.0, 1.0), (5.0, 1.0), (5.0, 4.0), (0.0, 4.0)]))


@pytest.mark.parametrize("com_lista", [False, True])
def test_mover_laje_sozinha_recusa_com_ou_sem_lista(com_lista):
    """A laje apoiada nas quatro vigas não anda sozinha, tenha ela a lista `vigas_contorno` ou não; com as quatro
    vigas na seleção, anda (+1 m em x: (1; 0), (6; 0), (6; 4), (1; 4))."""
    ed, pav, pilares, vigas, laje, _ = _edificio(com_lista)
    with pytest.raises(cm.ComandoRecusado, match="L1: o contorno vem das vigas"):
        cm.mover(ed, [laje.id], 1.0, 0.0)
    assert cm.lajes_presas(ed, [laje.id, vigas[0].id]) == [laje.id]
    dif = cm.mover(ed, [laje.id, *[v.id for v in vigas]], 1.0, 0.0)
    novo = next(e.depois for e in dif.alterados if e.id == laje.id)
    assert _plano(novo.contorno) == pytest.approx(_plano([(1.0, 0.0), (6.0, 0.0), (6.0, 4.0), (1.0, 4.0)]))


def test_laje_solta_sem_apoio_continua_livre():
    """Laje desenhada à mão longe das vigas ((10; 10)–(12; 12)): sem apoio, fora da regra; o Estender estica."""
    ed, pav, *_ = _edificio()
    solta = Laje(nome="L9", contorno=[(10.0, 10.0), (12.0, 10.0), (12.0, 12.0), (10.0, 12.0)], espessura=0.1)
    pav.lajes.append(solta)
    assert cm.lajes_presas(ed, [solta.id]) == []
    dif = cm.estender(ed, [solta.id], (11.5, 9.5, 12.5, 12.5), 1.0, 0.0, pav.id)
    assert _plano(dif.alterados[0].depois.contorno) == pytest.approx(
        _plano([(10.0, 10.0), (13.0, 10.0), (13.0, 12.0), (10.0, 12.0)]))


# --- Pedido de 07/12/2026 14h00 Cuiabá: copiar, espelhar e mover o título da laje para um painel vazio cria a laje ---

def _dois_paineis():
    """Painéis 5 × 4 m lado a lado: V1 (y = 0, x de 0 a 10), V2 (y = 4, x de 0 a 10), V3 (x = 0), V4 (x = 5) e
    V5 (x = 10); L1 no painel da esquerda (título no centroide (2,5; 2)); o da direita, (5; 0)–(10; 4), vazio."""
    pav = Pavimento(nome="Tipo", cota=3.0)
    vigas = [Viga(nome="V1", pontos=[(0.0, 0.0), (10.0, 0.0)], b=0.15), Viga(nome="V2", pontos=[(0.0, 4.0), (10.0, 4.0)],
             b=0.15), Viga(nome="V3", pontos=[(0.0, 0.0), (0.0, 4.0)], b=0.15),
             Viga(nome="V4", pontos=[(5.0, 0.0), (5.0, 4.0)], b=0.15), Viga(nome="V5", pontos=[(10.0, 0.0), (10.0, 4.0)],
                                                                            b=0.15)]
    laje = Laje(nome="L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)], espessura=0.12)
    pav.vigas += vigas
    pav.lajes.append(laje)
    return Edificio(nome="E", pilares=[], pavimentos=[pav]), pav, {v.nome: v.id for v in vigas}, laje


DIREITA = {(5.0, 0.0), (10.0, 0.0), (10.0, 4.0), (5.0, 4.0)}


def _cantos(contorno):
    return {(round(x, 9), round(y, 9)) for x, y in contorno}


def test_painel_vazio_e_ocupado():
    """(7,5; 2) cai no painel da direita, vazio, com V1, V2, V4 e V5; (2,5; 2) cai no da L1 → None (só ignorando a
    própria L1 ele conta como vazio)."""
    ed, pav, v, laje = _dois_paineis()
    contorno, ids = cm.painel_vazio(ed, pav.id, (7.5, 2.0))
    assert _cantos(contorno) == DIREITA and set(ids) == {v["V1"], v["V2"], v["V4"], v["V5"]}
    assert cm.painel_vazio(ed, pav.id, (2.5, 2.0)) is None
    assert cm.painel_vazio(ed, pav.id, (2.5, 2.0), ignorar=[laje.id]) is not None
    assert cm.painel_vazio(ed, pav.id, (20.0, 2.0)) is None                 # fora de qualquer painel


def test_mover_a_laje_para_o_painel_vazio():
    """Mover L1 +5 m em x: o título vai a (7,5; 2), no painel vazio → a L1 toma o contorno dele; +1 m: o título fica
    na própria L1 → recusa (presa)."""
    ed, pav, v, laje = _dois_paineis()
    dif = cm.mover(ed, [laje.id], 5.0, 0.0)
    novo = dif.alterados[0].depois
    assert _cantos(novo.contorno) == DIREITA and set(novo.vigas_contorno) == {v["V1"], v["V2"], v["V4"], v["V5"]}
    with pytest.raises(cm.ComandoRecusado, match="L1: o contorno vem das vigas"):
        cm.mover(ed, [laje.id], 1.0, 0.0)


def test_copiar_espelhar_e_girar_a_laje_para_o_painel_vazio():
    """Copiar +5 m, cópia espelhada pela reta x = 5 e cópia girada 180° em volta de (5; 2): o título (2,5; 2) vai a
    (7,5; 2) nos três → a cópia é uma laje nova no painel da direita; a L1 fica. Espelhar apagando: a L1 vai."""
    import math
    for fazer in (lambda e, i: cm.copiar(e, i, 5.0, 0.0),
                  lambda e, i: cm.espelhar(e, i, (5.0, 0.0), (5.0, 4.0)),
                  lambda e, i: cm.girar(e, i, (5.0, 2.0), math.pi, apagar_originais=False)):
        ed, pav, v, laje = _dois_paineis()
        dif = fazer(ed, [laje.id])
        copia = dif.criados[0].objeto
        assert _cantos(copia.contorno) == DIREITA and copia.id != laje.id and copia.nome == "L1'"
        assert _cantos(laje.contorno) == {(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)}
    ed, pav, v, laje = _dois_paineis()
    dif = cm.espelhar(ed, [laje.id], (5.0, 0.0), (5.0, 4.0), apagar_originais=True)
    assert _cantos(dif.alterados[0].depois.contorno) == DIREITA


def test_copia_para_painel_ocupado_fica_transladada():
    """Copiar +1 m: o título (3,5; 2) cai no painel da própria L1 (ocupado) → a cópia fica como a translação a pôs,
    (1; 0)–(6; 4), como antes do pedido (a consistência acusa a sobreposição)."""
    ed, pav, v, laje = _dois_paineis()
    copia = cm.copiar(ed, [laje.id], 1.0, 0.0).criados[0].objeto
    assert _cantos(copia.contorno) == {(1.0, 0.0), (6.0, 0.0), (6.0, 4.0), (1.0, 4.0)}


def test_grip_do_titulo_leva_a_laje_ao_painel_vazio():
    """Título arrastado (5; 0) do centroide (2,5; 2) → (7,5; 2), no painel vazio: a L1 vai para ele, título automático.
    Arrastado (1; 0) → (3,5; 2), dentro da L1: só o deslocamento do título muda."""
    ed, pav, v, laje = _dois_paineis()
    novo = cm.mover_titulo_da_laje(ed, laje.id, (5.0, 0.0)).alterados[0].depois
    assert _cantos(novo.contorno) == DIREITA and novo.deslocamento_titulo is None
    novo = cm.mover_titulo_da_laje(ed, laje.id, (1.0, 0.0)).alterados[0].depois
    assert _cantos(novo.contorno) == _cantos(laje.contorno) and novo.deslocamento_titulo == (1.0, 0.0)
