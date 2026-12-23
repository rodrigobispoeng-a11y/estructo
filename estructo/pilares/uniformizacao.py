"""U.10b2n: uniformização da armadura longitudinal entre os lances de um pilar (D-228). Sem Qt.

Critérios (Central de critérios, categoria Pilares; `OpcoesPilar`):
- regra do Eng. Rodrigo (15/11/2026), `pilares_lance_superior_nao_excede`, ligada por padrão: o lance de cima nunca
  tem bitola maior nem mais barras que o lance de baixo. Vale em qualquer modo e é aplicada por último, de cima para
  baixo, aumentando a armadura do lance de baixo quando preciso (nunca reduz armadura: a favor da segurança). Se um lance
  fica sem arranjo por causa da bitola trocada entre lances, a regra recomeça da pré-seleção (D-2603);
- modo de seleção das bitolas entre lances, `pilares_selecao_bitolas_lances`, nos três modos do critério K39 do TQS
  (documentação do TQS Pilar, "Seleção das bitolas"; leitura parafraseada em D-228):
  - "Por lance" (K39 = 0): de baixo para cima, cada lance fica com a bitola do lance de baixo quando o arranjo mais
    leve com ela tem área até (1 + p) × a do arranjo mais leve do lance;
  - "Intervalos de suavização" (K39 = 1): de cima para baixo, dentro de cada intervalo (lances seguidos em que a
    bitola da pré-seleção não diminui para baixo) o número de barras não diminui para baixo; o lance prefere a bitola
    do lance de cima quando a área fica até (1 + p) × a da pré-seleção;
  - "Intervalo único" (K39 = 2): como o anterior, com um só intervalo no pilar e também a área não diminuindo para
    baixo (as descontinuidades aumentam a armadura onde preciso);
- p = `pilares_porcentagem_admissivel_lances` (%);
- mesma distribuição (fatia 2 de pilares, 19/11/2026, D-419), `pilares_mesma_distribuicao_lances`, ligada por padrão:
  lances seguidos com a mesma bitola e o mesmo número de barras, mas distribuídas de outro jeito nas faces (5 × 2 e
  4 × 3, por exemplo), ficam com a distribuição do lance de cima, para as barras de baixo encontrarem as de cima no
  traspasse; o lance de baixo é refeito com ela e, se não atende, o de cima com a do de baixo; senão ficam como estão.

Pré-seleção = o arranjo de menor peso de cada lance (`calculadora.dimensionar_lance`). Cada troca refaz o lance com o
filtro de arranjos (`DadosPilar.restricao`), de modo que toda a verificação do lance (2ª ordem, detalhamento, torção,
estribos) vale para o arranjo final. Lance não dimensionado (exceção) quebra a cadeia: os vizinhos não se comparam
através dele. Exceção (D-2063, critério `pilares_regra_atravessa_recusado`): na regra do lance de cima, o lance é
comparado com o lance dimensionado mais próximo acima, pulando os recusados. Com o critério
`pilares_aco_crescente_prumada` (D-2064, desligado por padrão), a regra também pede área não menor que a do lance de
cima: aço, número de barras e bitola crescentes de cima para baixo, como as pranchas do escritório (OBRA-7: um lance do meio recusado pelo
traspasse da 17.3.5.3.2 deixava os de baixo sem a regra, com menos aço que os de cima).
"""
from __future__ import annotations

from dataclasses import dataclass

POR_LANCE = "Por lance"
INTERVALOS = "Intervalos de suavização"
UNICO = "Intervalo único"
MODOS = (POR_LANCE, INTERVALOS, UNICO)


class UniformizacaoImpossivel(ValueError):
    """Nenhum arranjo do lance atende à regra do lance de cima (bitola e número de barras)."""


@dataclass(frozen=True)
class CriterioLances:
    modo: str = POR_LANCE
    porcentagem: float = 10.0          # %, entre as áreas (D-228)
    superior_nao_excede: bool = True   # regra do Eng. Rodrigo (15/11/2026)
    mesma_distribuicao: bool = True    # D-419 (19/11/2026)
    atravessa_recusado: bool = False   # D-2063: a regra do lance de cima pula o lance recusado
    crescente: bool = False            # D-2064: na regra, a área do lance também não diminui para baixo

    def __post_init__(self):
        if self.modo not in MODOS:
            raise ValueError(f"modo de seleção das bitolas entre lances desconhecido: {self.modo}")


# G3 (12/12/2026): os filtros de arranjo da uniformização são objetos com os dados explícitos (antes, funções internas
# com valores padrão): o mesmo teste e o mesmo motivo, mas com pickle, para o lance refeito também ser guardado entre
# processamentos (`memoria_lances`, a chave leva o filtro com os dados dele).
@dataclass(frozen=True)
class _MesmaBitola:
    phi: float

    def __call__(self, x):
        return None if x.bitola_max_mm == self.phi and x.bitola_min_mm == self.phi else \
            f"uniformização entre lances: bitola diferente de φ{_fmt(self.phi)} do lance de baixo"


@dataclass(frozen=True)
class _Cond:
    s: object
    unico: bool

    def __call__(self, x):
        s = self.s
        if x.n_barras < s.n_barras:
            return f"uniformização entre lances: {x.n_barras} barras < {s.n_barras} do lance de cima"
        if self.unico and x.area < s.area - 1e-12:
            return "uniformização entre lances: área menor que a do lance de cima (intervalo único)"
        return None


@dataclass(frozen=True)
class _Suave:
    s: object
    cond: _Cond

    def __call__(self, x):
        m = self.cond(x)
        if m is None and x.bitola_max_mm != self.s.bitola_max_mm:
            m = f"uniformização entre lances: bitola diferente de φ{_fmt(self.s.bitola_max_mm)} do lance de cima"
        return m


@dataclass(frozen=True)
class _Regra:
    s: object
    crescente: bool

    def __call__(self, x):
        s = self.s
        if x.bitola_max_mm < s.bitola_max_mm or x.bitola_min_mm < s.bitola_min_mm:   # bitolas mistas também
            return (f"uniformização entre lances: φ{_fmt(x.bitola_min_mm)}–{_fmt(x.bitola_max_mm)} menor que "
                    f"φ{_fmt(s.bitola_min_mm)}–{_fmt(s.bitola_max_mm)} do lance de cima")
        if x.n_barras < s.n_barras:
            return f"uniformização entre lances: {x.n_barras} barras < {s.n_barras} do lance de cima"
        if self.crescente and x.area < s.area - 1e-12:
            return "uniformização entre lances: área menor que a do lance de cima (aço crescente na prumada, D-2064)"
        return None


@dataclass(frozen=True)
class _IgualA:
    alvo: object

    def __call__(self, x):
        return None if _distribuicao(x) == _distribuicao(self.alvo) else \
            f"uniformização entre lances: distribuição diferente de {self.alvo.descricao()} (D-419)"


def _ok(r) -> bool:
    return not isinstance(r, Exception)


def _arr(r):
    return r.escolha.arranjo


def _fmt(v: float) -> str:
    return f"{v:g}".replace(".", ",")


def _regra_de_cima(chaves, lances, criterio_de, redimensionar) -> list:
    """A regra do lance de cima (Eng. Rodrigo, 15/11/2026), de cima para baixo, a partir dos arranjos de `lances`."""
    final = list(lances)
    for i in range(1, len(chaves)):
        crit = criterio_de(chaves[i])
        if not (crit.superior_nao_excede or crit.crescente):
            continue
        cima, atual = final[i - 1], final[i]
        if crit.atravessa_recusado and not _ok(cima):        # D-2063: o dimensionado mais próximo acima
            cima = next((final[j] for j in range(i - 2, -1, -1) if _ok(final[j])), cima)
        if not (_ok(cima) and _ok(atual)):
            continue
        s = _arr(cima)
        regra = _Regra(s, crit.crescente)
        if regra(_arr(atual)) is None:
            continue
        r = redimensionar(chaves[i], regra)
        final[i] = r if _ok(r) else UniformizacaoImpossivel(
            f"nenhum arranjo do lance atende ao lance de cima ({s.descricao()}): bitola e número de barras do lance "
            f"de cima não maiores que os de baixo (critério pilares_lance_superior_nao_excede; {r})")
    return final


def _impossiveis(lances) -> int:
    return sum(isinstance(r, UniformizacaoImpossivel) for r in lances)


def uniformizar(lances, criterio_de, redimensionar) -> dict:
    """`lances`: [(chave, resultado ou exceção)] de UM pilar, de cima para baixo. `criterio_de(chave)` →
    `CriterioLances` (o do lance de baixo de cada par). `redimensionar(chave, aceita)` → resultado ou exceção do lance
    refeito com o filtro `aceita(arranjo) → motivo ou None`. Devolve {chave: resultado ou exceção} final."""
    chaves = [c for c, _ in lances]
    pre = [r for _, r in lances]
    final = list(pre)
    tol = [1.0 + criterio_de(c).porcentagem / 100.0 for c in chaves]
    # --- modo "Por lance": de baixo para cima, a bitola do lance de baixo -------------------------------------------
    for i in range(len(chaves) - 2, -1, -1):
        crit = criterio_de(chaves[i + 1])
        cima, baixo = final[i], final[i + 1]
        if crit.modo != POR_LANCE or not (_ok(cima) and _ok(baixo)):
            continue
        phi = _arr(baixo).bitola_max_mm
        a = _arr(cima)
        if a.bitola_max_mm == phi and a.bitola_min_mm == phi:
            continue
        r = redimensionar(chaves[i], _MesmaBitola(phi))
        if _ok(r) and _arr(r).area <= tol[i] * a.area + 1e-12:
            final[i] = r
    # --- modos com intervalo: de cima para baixo -------------------------------------------------------------------
    for i in range(1, len(chaves)):
        crit = criterio_de(chaves[i])
        cima, atual = final[i - 1], final[i]
        if crit.modo == POR_LANCE or not (_ok(cima) and _ok(atual) and _ok(pre[i - 1])):
            continue
        if crit.modo == INTERVALOS and _arr(pre[i]).bitola_max_mm < _arr(pre[i - 1]).bitola_max_mm:
            continue                                  # a bitola da pré-seleção diminui para baixo: novo intervalo
        s = _arr(cima)
        cond = _Cond(s, crit.modo == UNICO)
        suave = _Suave(s, cond)
        a_atual = _arr(atual)
        r = redimensionar(chaves[i], suave) if suave(a_atual) is not None else atual
        if _ok(r) and _arr(r).area <= tol[i] * a_atual.area + 1e-12:
            final[i] = r
        elif cond(a_atual) is not None:               # o arranjo atual não serve: o mais leve que atende
            forcado = redimensionar(chaves[i], cond)
            if _ok(forcado):                          # sem arranjo que atenda, fica o atual (a regra decide depois)
                final[i] = forcado
    # --- regra do Eng. Rodrigo: de cima para baixo, por último ------------------------------------------------------
    com_regra = _regra_de_cima(chaves, final, criterio_de, redimensionar)
    if _impossiveis(com_regra) and any(x is not y for x, y in zip(final, pre)):
        # D-2603: a escolha da bitola entre lances pode trocar poucas barras grossas por muitas finas (6 φ 25 por 36 φ 10)
        # e deixar um lance de baixo sem arranjo; aí a regra recomeça da pré-seleção de cada lance
        da_pre = _regra_de_cima(chaves, pre, criterio_de, redimensionar)
        if _impossiveis(da_pre) < _impossiveis(com_regra):
            com_regra = da_pre
    final = com_regra
    # --- mesma distribuição das barras nas faces (D-419): de cima para baixo, por último -----------------------------
    for i in range(1, len(chaves)):
        if not criterio_de(chaves[i]).mesma_distribuicao:
            continue
        cima, atual = final[i - 1], final[i]
        if not (_ok(cima) and _ok(atual)):
            continue
        s, a = _arr(cima), _arr(atual)
        if not (_distribuicao(s) and _distribuicao(a)) or _distribuicao(s) == _distribuicao(a):
            continue
        if (s.n_barras, s.bitola_min_mm, s.bitola_max_mm) != (a.n_barras, a.bitola_min_mm, a.bitola_max_mm):
            continue
        r = redimensionar(chaves[i], _IgualA(s))
        if _ok(r):
            final[i] = r
            continue
        r = redimensionar(chaves[i - 1], _IgualA(a))
        if _ok(r):
            final[i - 1] = r
    return dict(zip(chaves, final))


def _distribuicao(arr):
    """(nx, ny, bitola, bitola de canto) do arranjo retangular; None nas outras formas (circular, L, U)."""
    if not (hasattr(arr, "nx") and hasattr(arr, "ny")):
        return None
    return arr.nx, arr.ny, arr.bitola_mm, getattr(arr, "bitola_canto_mm", None)
