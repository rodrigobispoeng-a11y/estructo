"""Prévia fantasma do lançamento na vista 3D (J.2g, pedido de 09/11/2026). Sem Qt.

Os prismas saem das mesmas funções que desenham o modelo (`estructo.geometria.solidos`) sobre um elemento
provisório, que nunca entra no edifício: o que a prévia mostra é o que o clique vai criar.
"""
from __future__ import annotations

from estructo.geometria import solidos as so

PREFIXO = "previa:"            # id dos prismas da prévia (não colide com o id de um elemento do modelo)


def _marcar(prismas):
    from dataclasses import replace
    return [replace(p, id=PREFIXO + p.id, elemento_id=PREFIXO + p.elemento_id) for p in prismas]


def solidos_da_previa_3d(edificio, tipo: str, pontos3d) -> list:
    """N.2b: prévia do sólido de volumetria pelos pontos clicados no 3D mais o cursor (m, absolutos)."""
    from estructo.geometria.volumetria import solidos_da_volumetria
    from estructo.modelo.volumetria import objetos_do_3d
    achado = objetos_do_3d(edificio, tipo, pontos3d)
    if achado is None:
        return []
    pav_id, objetos = achado
    return _marcar([s for obj in objetos for s in solidos_da_volumetria(edificio, obj, pav_id)])


def solidos_da_previa(edificio, pavimento_id: str, tipo: str, pontos, opcoes: dict) -> list:
    """Prismas do elemento que o lançamento vai criar. `tipo`: "Pilar" (pontos = [ponto de inserção]), "Viga"
    (vértices já clicados mais o cursor) ou "Laje" (contorno do vazio). `opcoes`: as da barra de opções (b, h,
    angulo, insercao; dfs, alinhamento; h da laje). Sem dados suficientes, lista vazia."""
    from estructo.modelo import elementos as el
    pav = next((p for p in edificio.pavimentos if p.id == pavimento_id), None)
    if pav is None or not pontos:
        return []
    if tipo.startswith("Volumetria:"):               # N.2: "Volumetria:<tipo do sólido>"
        from estructo.geometria.volumetria import solidos_da_volumetria
        from estructo.modelo.volumetria import objetos_dos_pontos
        objetos = objetos_dos_pontos(tipo.split(":", 1)[1], pontos)       # N.4c2: o paramétrico tem vários
        return _marcar([s for obj in objetos for s in solidos_da_volumetria(edificio, obj, pavimento_id)])
    if tipo == "Pilar":
        b, h = opcoes.get("b"), opcoes.get("h")
        if not b or not h:
            return []
        plantas = sorted(edificio.pavimentos, key=lambda p: p.cota)
        pilar = el.Pilar(nome="previa")
        pilar.nasce_pavimento_id = plantas[0].id                   # como o pilar novo (janelas.elementos.novo_pilar)
        pilar.morre_pavimento_id = plantas[-1].id                   # chega ao nível mais alto (D-590)
        el.sincronizar_lances(edificio, pilar)
        pilar.x, pilar.y = float(pontos[0][0]), float(pontos[0][1])
        pilar.angulo = opcoes.get("angulo") or 0.0
        pilar.insercao = opcoes.get("insercao") or "Centro"
        for lance in pilar.lances:
            lance.b, lance.h, lance.perfil = b, h, opcoes.get("perfil") or ""
        el.definir_forma(pilar, opcoes.get("forma") or "Retangular")      # 20/11/2026: L, U, T e circular
        return _marcar(so.solidos_do_pilar(edificio, pilar))
    if tipo == "Viga":
        if len(pontos) < 2 or not opcoes.get("b") or not opcoes.get("h"):
            return []
        viga = el.Viga(nome="previa")
        viga.pontos = [(float(x), float(y)) for x, y in pontos]
        viga.b, viga.h = opcoes["b"], opcoes["h"]
        viga.dfs = opcoes.get("dfs") or 0.0
        viga.alinhamento = opcoes.get("alinhamento") or viga.alinhamento
        viga.perfil = opcoes.get("perfil") or ""
        if viga.perfil:                                   # MET.20b
            from estructo.geometria.solidos_metalicos import das_vigas_do_pavimento
            return _marcar(das_vigas_do_pavimento(edificio, pav, [viga]).get(viga.id, []))
        return _marcar(so.solidos_da_viga(edificio, viga, pavimento_id))
    if tipo == "Laje":
        if len(pontos) < 3 or not opcoes.get("h"):
            return []
        laje = el.Laje(nome="previa")
        laje.contorno = [(float(x), float(y)) for x, y in pontos]
        laje.espessura = opcoes["h"]
        return _marcar(so.solidos_da_laje(edificio, laje, pavimento_id))
    return []
