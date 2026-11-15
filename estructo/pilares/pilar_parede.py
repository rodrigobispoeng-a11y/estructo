"""U.11a1: pilar-parede, a dispensa da análise dos efeitos localizados de 2ª ordem (15.9.2) por lâmina. Sem Qt; m.

- Pilar-parede (14.4.2.4): em alguma lâmina a maior dimensão da seção passa de 5 vezes a menor.
- Lâminas (`laminas.laminas_da_secao`) e as extremidades verticais de cada uma: uma extremidade é "apoiada" quando
  outra lâmina encosta nela (a perna da L, a alma e as abas da U); senão é "livre". O usuário pode trocar qualquer uma
  por "livre", "apoiada" ou "engastada" (`vinculos`).
- Largura b da lâmina na Figura 15.4: o comprimento do eixo dela estendido até a face externa da lâmina que a apoia
  (a aba da U vai até a face de fora da alma). HIPÓTESE CONSERVADORA (D-306): b maior dá β = ℓ/b menor e ℓe maior nos
  casos B e C.
- ℓe pela Figura 15.4, com β = ℓ/b:
  A (as duas livres): ℓe = ℓ;
  B (uma apoiada, a outra livre): ℓe = ℓ/(1 + (β/3)²) ≥ 0,3·ℓ;
  C (as duas apoiadas): ℓe = ℓ/(1 + β²) se β ≤ 1; ℓe = ℓ/(2β) se β > 1;
  D (uma engastada, a outra livre): ℓe = 2b ≤ ℓ se β ≥ 7; o caso B se β < 7.
  Engastada com a outra apoiada ou engastada vai como C (a figura não traz o caso; o engaste só reduziria ℓe:
  CONSERVADOR, D-306).
- λi = 3,46·ℓe/hi; dispensa se λi < 35 em todas as lâminas e a condição a) (base e topo fixados nas lajes, que fazem
  o diafragma) vale. Com topo e base engastados e β ≤ 1, λi × 0,85 (15.9.2).
"""
from __future__ import annotations

from dataclasses import dataclass

LIVRE, APOIADA, ENGASTADA = "livre", "apoiada", "engastada"
VINCULOS = (LIVRE, APOIADA, ENGASTADA)
LIMITE_DISPENSA = 35.0      # 15.9.2 b)
LIMITE_PROCESSO = 90.0      # 15.9.3: processo aproximado só com λi < 90


def eh_pilar_parede(laminas) -> bool:
    """14.4.2.4: alguma lâmina com a maior dimensão maior que 5 vezes a menor."""
    return any(max(lam.comprimento, lam.espessura) > 5.0 * min(lam.comprimento, lam.espessura) for lam in laminas)


def comprimento_equivalente(ell: float, b: float, vinculos: tuple[str, str]) -> tuple[float, str]:
    """(ℓe, caso da Figura 15.4) da lâmina de largura `b` e altura `ell` (m) com os vínculos das duas extremidades
    verticais."""
    if any(v not in VINCULOS for v in vinculos):
        raise ValueError(f"vínculo desconhecido: {vinculos}")
    beta = ell / b
    presos = [v for v in vinculos if v != LIVRE]
    if not presos:
        return ell, "A"

    def caso_b():
        return max(ell / (1.0 + (beta / 3.0) ** 2), 0.3 * ell), "B"
    if len(presos) == 1:
        if presos[0] == ENGASTADA and beta >= 7.0:
            return min(2.0 * b, ell), "D"
        return caso_b()
    return (ell / (1.0 + beta ** 2) if beta <= 1.0 else ell / (2.0 * beta)), "C"


@dataclass(frozen=True)
class LaminaVerificada:
    id: str
    b: float                     # m, largura na Figura 15.4
    espessura: float             # m, hi
    vinculos: tuple[str, str]    # extremidades do eixo: (u0, v0) e (u1, v1)
    caso: str                    # A, B, C ou D da Figura 15.4
    le: float                    # m
    lam: float                   # λi (já com o 0,85, se couber)
    reduzida: bool               # λi × 0,85 (topo e base engastados, β ≤ 1)

    @property
    def dispensa(self) -> bool:
        return self.lam < LIMITE_DISPENSA


@dataclass(frozen=True)
class DispensaLocalizados:
    pilar_parede: bool
    fixado_nas_lajes: bool
    laminas: tuple[LaminaVerificada, ...]

    @property
    def dispensa(self) -> bool:
        """15.9.2: dispensa a análise dos efeitos localizados (a) e b) em todas as lâminas)."""
        return self.fixado_nas_lajes and all(lam.dispensa for lam in self.laminas)

    @property
    def processo_aproximado(self) -> bool:
        """15.9.3: o processo aproximado das faixas vale (λi < 90 em todas as lâminas)."""
        return all(lam.lam < LIMITE_PROCESSO for lam in self.laminas)

    @property
    def porque(self) -> str:
        if self.dispensa:
            return "efeitos localizados dispensados (15.9.2): λi < 35 em todas as lâminas"
        if not self.fixado_nas_lajes:
            return "efeitos localizados não dispensados: base e topo sem fixação às lajes (15.9.2 a)"
        ruins = ", ".join(f"{lam.id} (λ = {lam.lam:.1f})".replace(".", ",") for lam in self.laminas
                          if not lam.dispensa)
        return f"efeitos localizados a considerar (15.9.2 b): λi ≥ 35 em {ruins}"


def _eixo(lam):
    L = lam.comprimento
    return (lam.u1 - lam.u0) / L, (lam.v1 - lam.v0) / L, L


def _cantos(lam):
    du, dv, _L = _eixo(lam)
    nu, nv = -dv * lam.espessura / 2.0, du * lam.espessura / 2.0
    return [(lam.u0 + nu, lam.v0 + nv), (lam.u0 - nu, lam.v0 - nv), (lam.u1 + nu, lam.v1 + nv),
            (lam.u1 - nu, lam.v1 - nv)]


def _caixa(lam):
    us, vs = zip(*_cantos(lam))
    return min(us), min(vs), max(us), max(vs)


def _encostam(a, b, tol=1e-9) -> bool:
    (au0, av0, au1, av1), (bu0, bv0, bu1, bv1) = _caixa(a), _caixa(b)
    return au0 <= bu1 + tol and bu0 <= au1 + tol and av0 <= bv1 + tol and bv0 <= av1 + tol


def vinculos_automaticos(laminas) -> dict:
    """{id: ((vínculo da extremidade 0, da extremidade 1), b)}: extremidade apoiada quando outra lâmina encosta
    nela (o encontro fica a até uma espessura da outra lâmina do fim do eixo); b estendido até a face externa das
    lâminas que a apoiam (cabeçalho)."""
    out = {}
    for lam in laminas:
        du, dv, L = _eixo(lam)
        v0, v1, t_min, t_max = LIVRE, LIVRE, 0.0, L
        for outra in laminas:
            if outra is lam or not _encostam(lam, outra):
                continue
            ts = [(u - lam.u0) * du + (v - lam.v0) * dv for u, v in _cantos(outra)]
            lo, hi = min(ts), max(ts)
            # o encontro vale para a extremidade mais perto do centro dele; no meio do eixo (T) não apoia
            if (lo + hi) / 2.0 <= L / 2.0 and lo <= outra.espessura + 1e-9:
                v0, t_min = APOIADA, min(t_min, lo)
            elif (lo + hi) / 2.0 > L / 2.0 and hi >= L - outra.espessura - 1e-9:
                v1, t_max = APOIADA, max(t_max, hi)
        out[lam.id] = ((v0, v1), t_max - t_min)
    return out


def dispensa_efeitos_localizados(laminas, comprimento: float, *, fixado_nas_lajes: bool = False,
                                 engastado_topo_base: bool = False, vinculos: dict | None = None
                                 ) -> DispensaLocalizados:
    """15.9.2 para as `laminas` (`laminas.LaminaPilar`) do lance de altura `comprimento` (m, ℓ). `vinculos`:
    {id: (v0, v1)} do usuário, no lugar dos automáticos. `engastado_topo_base`: topo e base engastados (λi × 0,85
    com β ≤ 1); padrão não (sem o redutor: CONSERVADOR). `fixado_nas_lajes` (condição a): padrão não (sem dispensa:
    CONSERVADOR); o modelo informa pelo diafragma dos pavimentos (U.11a2)."""
    auto = vinculos_automaticos(laminas)
    out = []
    for lam in laminas:
        vs, b = auto[lam.id]
        vs = tuple((vinculos or {}).get(lam.id, vs))
        le, caso = comprimento_equivalente(comprimento, b, vs)
        lam_i = 3.46 * le / lam.espessura
        reduz = engastado_topo_base and comprimento / b <= 1.0
        out.append(LaminaVerificada(lam.id, b, lam.espessura, vs, caso, le, lam_i * (0.85 if reduz else 1.0), reduz))
    return DispensaLocalizados(eh_pilar_parede(laminas), fixado_nas_lajes, tuple(out))
