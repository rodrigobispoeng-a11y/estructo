"""IU.F130 (16/12/2026): os vizinhos do recorte 3D de cada comando pelas caixas em vetor guardadas na cena
(`encontros.IndiceVizinhos`), postas em dia elemento a elemento, em vez de percorrer os prismas em Python.

Oráculo: a definição de `encontros.vizinhos` escrita por extenso (prisma a prisma e alterado a alterado, a mesma do
teste do IU.F127) sobre os prismas da cena naquele momento, depois de cada troca aleatória de elementos (mudar, apagar,
criar), com compactação no meio; e, na Cena3D, o conjunto que `aplicar` devolve igual ao da conta por extenso."""
from __future__ import annotations

import random

from estructo.geometria import encontros as en
from tests.test_vizinhos_caixas_que_bastam_iu_f127 import _prisma, _vizinhos_por_extenso


def _cena_aleatoria(rng, n=300):
    """Elementos de 1 a 3 prismas; parte deles com prismas de outro `elemento_id` sob a chave (as cubetas
    `<laje>#cubeta:k` ficam sob a laje) e parte com o mesmo prisma repetido na lista."""
    por = {}
    for i in range(n):
        ident = f"e{i}"
        por[ident] = _prismas_do_elemento(rng, ident)
    return por


def _prismas_do_elemento(rng, ident):
    x, y = rng.uniform(0, 30), rng.uniform(0, 30)
    z0 = rng.choice((0.0, 3.0, 6.0))
    tipo = rng.choice(("Viga", "Pilar", "Laje"))
    saida = [_prisma(ident, tipo, (x, y, x + rng.uniform(0.2, 4), y + rng.uniform(0.2, 4)), z0, z0 + 3.0)]
    if tipo == "Laje" and rng.random() < 0.6:            # cubetas sob a chave da laje, com o próprio elemento
        for j in range(rng.randint(1, 4)):
            cx, cy = x + 0.6 * j, y + rng.uniform(0, 0.5)
            saida.append(_prisma(f"{ident}#cubeta:{j}", "Cubeta", (cx, cy, cx + 0.5, cy + 0.5), z0 + 2.7, z0 + 3.0))
    if rng.random() < 0.1:
        saida.append(saida[0])                            # o mesmo prisma duas vezes
    return saida


def test_indice_igual_a_conta_por_extenso_depois_de_trocas(monkeypatch):
    monkeypatch.setattr(en.IndiceVizinhos, "COMPACTAR_ACIMA", 64)      # compacta várias vezes no caminho
    rng = random.Random(130)
    por = _cena_aleatoria(rng)
    indice = en.IndiceVizinhos(por)
    criados = 0
    for passo in range(400):
        ident = rng.choice(list(por)) if por and rng.random() < 0.85 else f"novo{criados}"
        criados += ident.startswith("novo")
        antigos = list(por.get(ident, ()))
        if rng.random() < 0.2 and ident in por:
            del por[ident]
            novos = []
        else:
            novos = _prismas_do_elemento(rng, ident)
            por[ident] = novos
        indice.trocar(ident, novos)
        prismas = [p for lista in por.values() for p in lista]
        alterados = antigos + novos
        if rng.random() < 0.3:
            alterados = alterados * 2                     # antes e depois iguais (mover de 0 cm), embaralhados
            rng.shuffle(alterados)
        assert indice.vizinhos(alterados) == _vizinhos_por_extenso(prismas, alterados), passo
        assert indice.vizinhos(alterados) == en._vizinhos(prismas, alterados), passo
        if passo % 50 == 0:
            assert _conteudo(indice) == sorted((p.elemento_id, *en._caixa(p), p.z0, p.z1) for p in prismas)
    assert any("#cubeta:" in p.elemento_id for lista in por.values() for p in lista)
    assert len(indice._vivas) < sum(map(len, por.values())) / 0.7 + 2      # compactou


def _conteudo(indice):
    """As linhas vivas do índice: (elemento, caixa e cotas), em ordem."""
    return sorted((d, *map(float, c)) for d, c, v in zip(indice._donos, indice._cx, indice._vivas) if v)


def test_cena3d_aplicar_usa_o_indice_e_da_o_mesmo(monkeypatch):
    """Na cena: o índice nasce na 1ª diferença, segue as trocas (mudar, apagar) e cai quando a cena é montada de
    novo; o que `aplicar` manda refazer é o conjunto da conta por extenso."""
    from estructo.cena3d import Cena3D
    from estructo.modelo import comandos as cm
    from tests.test_cena3d import _edificio

    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    assert cena._indice_vizinhos is None
    refeitos = []
    monkeypatch.setattr(cena, "_atualizar_exibidos", lambda elementos=None: refeitos.append(elementos))
    viga = e.pavimentos[1].vigas[0]
    pilar = e.pilares[0]
    # o pilar depois de cada troca da viga: as caixas da viga no índice têm de ser as novas (e sumir no apagar)
    passos = [(viga.id, lambda: cm.alterar(e, viga.id, b=0.20)), (pilar.id, lambda: cm.alterar(e, pilar.id, x=1.01)),
              (viga.id, lambda: cm.alterar(e, viga.id, pontos=[(0.0, 0.0), (0.5, 0.0)])),
              (pilar.id, lambda: cm.alterar(e, pilar.id, x=1.0)),
              (viga.id, lambda: cm.apagar(e, [viga.id])), (pilar.id, lambda: cm.alterar(e, pilar.id, x=1.02))]
    for ident, dif_de in passos:
        antes = list(cena.por_elemento.get(ident, ()))
        dif = dif_de()
        cm.aplicar(e, dif)
        cena.aplicar(dif)
        assert cena._indice_vizinhos is not None
        prismas = [p for lista in cena.por_elemento.values() for p in lista]
        depois = list(cena.por_elemento.get(ident, ()))
        assert refeitos[-1] == _vizinhos_por_extenso(prismas, antes + depois), ident
        assert _conteudo(cena._indice_vizinhos) == sorted(
            (p.elemento_id, *en._caixa(p), p.z0, p.z1) for p in prismas), ident
    assert viga.id not in refeitos[-1]
    cena.carregar(e)
    assert cena._indice_vizinhos is None
