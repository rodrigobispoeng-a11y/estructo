"""As cargas lançadas nas peças e em planos (MET.35) nas barras do pórtico. Sem Qt.

A distância é a do eixo da peça. O pedaço que cai no trecho rígido junto do nó vai à ponta mais perto do trecho deformável, com o momento da
distância. A carga que varia ao longo da barra entra em `DEGRAUS` trechos uniformes, com a mesma força e o mesmo centro (D-3591).
"""
from __future__ import annotations

from collections import defaultdict
from dataclasses import replace

from estructo.analitico import barras_soltas
from estructo.analitico import contrato as ct
from estructo.analitico.cargas_em_planos import repartir
from estructo.modelo import cargas_3d as c3
from estructo.modelo.casos_carga import nome_do_caso
from estructo.modelo.ids import ordem_estavel

MOTIVO = "carga_na_peca"
MOTIVO_DO_PLANO = "carga_em_plano"
DEGRAUS = 12
MOTIVOS = {"Barra": barras_soltas.MOTIVO, "Viga": "trecho_viga", "Pilar": "lance_pilar"}


def tem(edificio) -> bool:
    return any(not c.nula for c in edificio.cargas_de_plano) or bool(c3.com_carga(edificio))


def no_portico(edificio, snap, geo, diag: list) -> tuple[list[ct.CargaBarra], list[ct.CargaConcentrada]]:
    """`geo`: `cargas._Geometria` do snapshot."""
    if not tem(edificio):
        return [], []
    pecas = c3.objetos(edificio)
    caminhos = [_no_arco(c, snap, geo) if getattr(pecas[c.id], "flecha", 0.0) else c for c in c3.caminhos(edificio)]
    a = _Aplicar(snap, geo, caminhos)

    def erro(codigo: str, texto: str, ident: str, gravidade: str = "erro") -> None:
        diag.append(ct.Diagnostico(gravidade, codigo, texto, ident))
    com_caminho = {c.id for c in caminhos}
    for x in pecas.values():
        if any(not c.nula for c in x.cargas_3d) and x.id not in com_caminho:
            erro("K2-CARGA-SEM-PECA", f"{x.nome}: a carga lançada na peça não entrou no cálculo (peça inclinada ou sem lance)", x.id)
    for caminho in sorted(caminhos, key=lambda c: (ordem_estavel(pecas[c.id]), c.ocorrencia)):
        peca = pecas[caminho.id]
        for k, c in enumerate(peca.cargas_3d):
            if c.nula:
                continue
            if c3.fora_da_peca(c, caminho.comprimento):
                erro("K2-CARGA-FORA", f"{peca.nome}: parte da carga {c.tipo.lower()} fica além do fim da peça e não entrou no cálculo", peca.id, "aviso")
            caso = nome_do_caso(edificio, c.caso, c.natureza)
            origem = ct.OrigemAnalitica(peca.id, peca.revisao, "carga", None, max(1, caminho.ocorrencia), 1, MOTIVO)
            chave = (peca.id, k, caminho.ocorrencia)
            for j, trecho in enumerate(caminho.trechos):
                v = c3.vetor(c, caminho.eixos(j))
                if c.tipo in c3.PONTUAIS:
                    if not trecho.s0 - 1e-9 <= c.inicio <= trecho.s1 + (c3.PLANO if j == len(caminho.trechos) - 1 else -1e-9):
                        continue
                    f = tuple(c.valor * x for x in v)
                    zero = (0.0, 0.0, 0.0)
                    a.pontual(caminho, trecho, min(c.inicio, trecho.s1), *((zero, f) if c.tipo == c3.MOMENTO else (f, zero)), caso, origem, chave)
                    continue
                fator = c3.fator_projetado(c, trecho.eixo)
                for t in c3.trechos(c, caminho.comprimento):
                    a.distribuida(caminho, trecho, t, tuple(fator * x for x in v), caso, origem, chave)
    por_chave = {(c.id, c.ocorrencia): c for c in caminhos}
    for c in sorted(edificio.cargas_de_plano, key=ordem_estavel):
        if c.nula:
            continue
        partes, sobra = repartir(c, caminhos)
        area = c3.area(c.pontos)
        if abs(sobra) > 1e-3 * abs(c.valor) * area:
            erro("K2-PLANO-SEM-PECA", f"carga {c.nome}: {_kn(sobra)} kN de {_kn(c.valor * area * c3.fator_do_plano(c))} kN não têm peça que os receba "
                 "no plano; feche o contorno nas peças ou mude a repartição", c.id)
        caso, v = nome_do_caso(edificio, c.caso, c.natureza), c3.vetor_do_plano(c)
        for (ident, ocorrencia), trechos in sorted(partes.items(), key=lambda x: (ordem_estavel(pecas[x[0][0]]), x[0][1])):
            caminho = por_chave[(ident, ocorrencia)]
            origem = ct.OrigemAnalitica(c.id, c.revisao, "carga", None, max(1, ocorrencia), 1, MOTIVO_DO_PLANO)
            for t in trechos:
                for trecho in caminho.trechos:
                    a.distribuida(caminho, trecho, t, v, caso, origem, (c.id, ident, ocorrencia))
    for ident in sorted(a.sem_barra):
        erro("K2-CARGA-SEM-PECA", f"{pecas[ident].nome}: a peça não está no pórtico e a carga lançada nela não entrou no cálculo", ident)
    return a.cargas, a.concentradas


def _no_arco(caminho, snap, geo):
    """O caminho do perfil curvo (AS.4c) pelos trechos retos em que o pórtico partiu o arco, para cada carga cair na barra certa."""
    dele = sorted((b for b in snap.barras if b.tipo == "portico" and b.origem and (b.origem[0].elemento_id, b.origem[0].motivo) == (caminho.id, barras_soltas.MOTIVO)),
                  key=lambda b: b.origem[0].intervalo)
    trechos = [c3.Trecho(*geo.trecho(b.id)[:2], *b.origem[0].intervalo, caminho.trechos[0].perfil) for b in dele]
    return replace(caminho, trechos=tuple(trechos)) if trechos else caminho


def fora_do_eixo(snap) -> set[str]:
    """As barras com carga lançada (na peça ou em plano) que não segue o eixo delas."""
    com = [c for c in (*snap.cargas, *snap.cargas_concentradas) if c.origem and c.origem[0].motivo in (MOTIVO, MOTIVO_DO_PLANO)]
    if not com:
        return set()
    from estructo.analitico.cargas import _Geometria
    geo, saida = _Geometria(snap), set()
    for c in com:
        a, b, comp = geo.trecho(c.barra_id)
        eixo = tuple((y - x) / comp for x, y in zip(a, b))
        vetor, momento = (c.q, (0.0, 0.0, 0.0)) if isinstance(c, ct.CargaBarra) else (c.forca, c.momento)
        if any(abs(x) > 1e-9 for x in (*_vetorial(vetor, eixo), *momento)):
            saida.add(c.barra_id)
    return saida


def _kn(v: float) -> str:
    return f"{abs(v):.1f}".replace(".", ",")


class _Aplicar:
    def __init__(self, snap, geo, caminhos) -> None:
        self.cargas: list[ct.CargaBarra] = []
        self.concentradas: list[ct.CargaConcentrada] = []
        self.sem_barra: set[str] = set()
        self.geo, self._faixas, self._n = geo, {}, 0
        self._da_peca = defaultdict(list)
        tipos = {c.id: MOTIVOS[c.tipo] for c in caminhos}
        for b in snap.barras:
            o = b.origem[0] if b.origem and b.tipo == "portico" else None
            if o is not None and tipos.get(o.elemento_id) == o.motivo:
                self._da_peca[(o.elemento_id, o.ocorrencia if o.motivo == "trecho_viga" else 0)].append(b.id)

    def faixas(self, caminho, trecho) -> list[tuple[float, float, str]]:
        """[(s da ponta i, s da ponta j, barra)] dos trechos deformáveis da peça nesta reta, em ordem."""
        chave = (caminho.id, caminho.ocorrencia, trecho.s0)
        if chave not in self._faixas:
            saida, u = [], trecho.eixo
            for ident in self._da_peca[(caminho.id, caminho.ocorrencia)]:
                a, b, comp = self.geo.trecho(ident)
                sa, sb = (trecho.s0 + sum((x - y) * e for x, y, e in zip(p, trecho.a, u)) for p in (a, b))
                meio = (sa + sb) / 2
                # a barra da outra reta da viga poligonal cai fora desta ou não segue a direção dela
                if comp > 1e-6 and trecho.s0 - 1e-6 <= meio <= trecho.s1 + 1e-6 and abs(sb - sa) > 0.9 * comp:
                    saida.append((sa, sb, ident))
            self._faixas[chave] = sorted(saida, key=lambda f: min(f[:2]))
        return self._faixas[chave]

    def _ident(self, prefixo: str, chave, caso: str, barra: str) -> str:
        self._n += 1
        return ct.id_curto(prefixo, *map(str, chave), caso, barra, self._n)

    def _por(self, barra: str, x: float, forca, momento, caso: str, origem, chave) -> None:
        comp = self.geo.trecho(barra)[2]
        forca, momento = (tuple(ct.arred(c) + 0.0 for c in v) for v in (forca, momento))
        if any(forca) or any(momento):
            self.concentradas.append(ct.CargaConcentrada(self._ident("CC", chave, caso, barra), caso, barra, min(max(ct.arred(x), 0.0), comp),
                                                         forca, momento, (origem,)))

    def pontual(self, caminho, trecho, s: float, forca, momento, caso: str, origem, chave) -> None:
        faixas = self.faixas(caminho, trecho)
        if not faixas:
            self.sem_barra.add(caminho.id)
            return
        sa, sb, barra = min(faixas, key=lambda f: max(min(f[:2]) - s, s - max(f[:2]), 0.0))
        perto = min(max(s, min(sa, sb)), max(sa, sb))
        braco = tuple((s - perto) * e for e in trecho.eixo)
        self._por(barra, (perto - sa) / (sb - sa) * self.geo.trecho(barra)[2], forca, _mais(momento, _vetorial(braco, forca)), caso, origem, chave)

    def distribuida(self, caminho, trecho, t, v, caso: str, origem, chave) -> None:
        """`t`: (s0, w0, s1, w1) ao longo da peça; `v`: a direção, com o fator."""
        t = c3._recortado(t, trecho.s0, trecho.s1)  # noqa: SLF001
        if t is None:
            return
        faixas = self.faixas(caminho, trecho)
        if not faixas:
            self.sem_barra.add(caminho.id)
            return
        anterior = trecho.s0
        for k, (sa, sb, barra) in enumerate(faixas):
            a, b, comp = min(sa, sb), max(sa, sb), self.geo.trecho(barra)[2]
            proxima = min(faixas[k + 1][:2]) if k + 1 < len(faixas) else None
            seguinte = trecho.s1 if proxima is None else (b + proxima) / 2
            self._no_rigido(t, anterior, a, a, sa, sb, barra, trecho, v, caso, origem, chave)
            self._no_rigido(t, b, seguinte, b, sa, sb, barra, trecho, v, caso, origem, chave)
            anterior = seguinte
            r = c3._recortado(t, a, b)  # noqa: SLF001
            if r is None:
                continue
            s0, w0, s1, w1 = r
            n = 1 if abs(w1 - w0) <= 1e-9 * max(abs(w0), abs(w1), 1e-9) else DEGRAUS
            for i in range(n):
                x0, x1 = (s0 + (s1 - s0) * j / n for j in (i, i + 1))
                # a inclinação dos degraus um pouco maior (n²/(n² − 1)) deixa exatos a força e o centro dela, e com eles as reações
                w = (w0 + w1) / 2 + ((w1 - w0) * ((i + 0.5) / n - 0.5) * n * n / (n * n - 1) if n > 1 else 0.0)
                xs = sorted((x - sa) / (sb - sa) * comp for x in (x0, x1))
                pedaco = None if xs[0] < 1e-6 and xs[1] > comp - 1e-6 else (max(0.0, ct.arred(xs[0])), min(comp, ct.arred(xs[1])))
                fator = (x1 - x0) / (comp if pedaco is None else pedaco[1] - pedaco[0])
                q = tuple(ct.arred(w * fator * c) + 0.0 for c in v)
                if any(q):
                    self.cargas.append(ct.CargaBarra(self._ident("CP", chave, caso, barra), caso, barra, q, (origem,), pedaco))

    def _no_rigido(self, t, de: float, ate: float, ponta: float, sa, sb, barra, trecho, v, caso, origem, chave) -> None:
        r = c3._recortado(t, de, ate) if ate > de else None  # noqa: SLF001
        if r is None:
            return
        s0, w0, s1, w1 = r
        n = s1 - s0
        total = (w0 + w1) / 2 * n
        em_volta = n * (w0 * (s0 - ponta) + w1 * (s1 - ponta)) / 2 - (w1 - w0) * n * n / 6          # ∫ w (s − ponta) ds
        forca = tuple(total * c for c in v)
        momento = _vetorial(tuple(em_volta * e for e in trecho.eixo), v)
        self._por(barra, (ponta - sa) / (sb - sa) * self.geo.trecho(barra)[2], forca, momento, caso, origem, chave)


def _vetorial(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _mais(a, b):
    return tuple(x + y for x, y in zip(a, b))
