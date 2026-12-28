"""MET.25d a MET.25h: mesa e alma de perfil I ou H sob força transversal localizada, sem enrijecedor (NBR 8800:2024, 5.7). Sem Qt.

A força atua na face de fora da mesa, perpendicular a ela e centrada na alma, como a que a mesa da viga leva ao pilar. O que passa da menor
resistência é o que os enrijecedores e as soldas deles recebem (5.7.9.1 a 5.7.9.3). Aqui também o painel de alma entre as mesas da viga (5.7.7), com a
chapa de reforço e o enrijecedor diagonal (D-3419), e o próprio enrijecedor transversal (5.7.9.1, 5.7.9.4 e 5.7.9.5; D-3920). Medidas em m, resistências em kN."""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from estructo.aco import ligacoes as lig
from estructo.aco.barras import SEM_ENRIJECEDOR, Elemento, Passo, _cortante, altura_plana, cortante_y, fator_chi
from estructo.aco.materiais import GAMA_A1, GAMA_A2, Aco, E
from estructo.aco.secoes import SecaoAco

KN = 1000.0                                  # de MN para kN: MPa × m²


@dataclass(frozen=True)
class Limite:
    """Um estado-limite e a resistência de cálculo dele, kN."""
    nome: str
    item: str
    rd: float
    todos: tuple["Limite", ...] = field(default=(), compare=False, repr=False)      # no menor deles, todos os que valem ali

    def sem(self, item: str) -> "Limite":
        """O menor dos outros estados-limite."""
        return _menor([x for x in self.todos or (self,) if x.item != item])

    def superados(self, forca: float) -> tuple[str, ...]:
        """Os itens dos estados-limite que `forca` (kN, sem sinal) passa."""
        return tuple(x.item for x in self.todos or (self,) if forca > x.rd)


def _pela_mesa_mais_fraca(limite, s: SecaoAco, *dados) -> Limite | None:
    """No I de mesas diferentes a força pode chegar a qualquer das duas: vale a de menor resistência."""
    todos = [limite(q, *dados) for q in ([replace(s, b=b, tf=t) for b, t in s.mesas] or [s])]
    return min((x for x in todos if x is not None), key=lambda x: x.rd, default=None)


def _menor(todos: list[Limite]) -> Limite:
    return replace(min(todos, key=lambda x: x.rd), todos=tuple(todos))


def flexao_da_mesa(s: SecaoAco, aco: Aco, ponta: float) -> Limite:
    """5.7.2, só na tração. `ponta`: distância da força à extremidade da barra."""
    rd = 6.25 * s.tf ** 2 * aco.fy / GAMA_A1 * KN
    return Limite("flexão local da mesa", "5.7.2", rd / 2 if ponta < 10 * s.tf else rd)


def escoamento_da_alma(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """5.7.3. `ln`: comprimento de atuação da força ao longo da barra. No perfil soldado, `raio` é zero: a perna do filete entre a mesa e a alma
    não é dado do catálogo, e sem ela k fica menor, a favor da segurança."""
    k = s.tf + s.raio
    return Limite("escoamento local da alma", "5.7.3", 1.10 * ((5.0 if ponta > s.h else 2.5) * k + ln) * aco.fy * s.tw / GAMA_A1 * KN)


def enrugamento_da_alma(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """5.7.4, só na compressão."""
    longe, r = ponta >= s.h / 2, ln / s.h
    parcela = 3 * r if longe or r <= 0.2 else 4 * r - 0.2
    rd = (0.66 if longe else 0.33) * s.tw ** 2 / GAMA_A1 * (1 + parcela * (s.tw / s.tf) ** 1.5) * math.sqrt(E * aco.fy * s.tf / s.tw)
    return Limite("enrugamento da alma", "5.7.4", rd * KN)


def flambagem_lateral_da_alma(s: SecaoAco, destravado: float) -> Limite | None:
    """5.7.5, na compressão com a rotação da mesa carregada impedida; None se ela não pode ocorrer. `destravado`: o maior comprimento sem
    contenção lateral que passa pela seção da força. Cr = 16E, o do momento acima do início do escoamento, que é o menor."""
    h = altura_plana(s)
    r = (h / s.tw) / (destravado / s.b)
    if r > 2.30:
        return None
    return Limite("flambagem lateral da alma", "5.7.5", 16 * E * s.tw ** 3 * s.tf / (GAMA_A1 * h ** 2) * (0.94 + 0.37 * r ** 3) * KN)


def _instabilidade(t: float, h: float, aco: Aco, na_ponta: bool) -> float:
    """5.7.6.2 e 5.7.6.3, kN, de uma placa de espessura `t` e altura `h`."""
    return 24 * t ** 3 * math.sqrt(E * aco.fy) / (GAMA_A1 * h) * KN / (2 if na_ponta else 1)


def instabilidade_da_alma(s: SecaoAco, aco: Aco, ponta: float, chapas: float = 0.0) -> Limite:
    """5.7.6: duas forças de compressão, uma em cada mesa, na mesma seção. `chapas`: kN que as de reforço somam (5.7.6.4; D-3922)."""
    return Limite("instabilidade da alma por compressão", "5.7.6", _instabilidade(s.tw, altura_plana(s), aco, ponta < s.h / 2) + chapas)


def na_tracao(s: SecaoAco, aco: Aco, ln: float, ponta: float) -> Limite:
    """O menor dos estados-limite da força que puxa a mesa."""
    return _menor([_pela_mesa_mais_fraca(flexao_da_mesa, s, aco, ponta), _pela_mesa_mais_fraca(escoamento_da_alma, s, aco, ln, ponta)])


def na_compressao(s: SecaoAco, aco: Aco, ln: float, ponta: float, destravado: float, par: bool = False, chapas: float = 0.0) -> Limite:
    """O menor dos estados-limite da força que empurra a mesa. `par`: a outra mesa também é empurrada na mesma seção; `chapas`: kN das de
    reforço."""
    todos = [_pela_mesa_mais_fraca(escoamento_da_alma, s, aco, ln, ponta), _pela_mesa_mais_fraca(enrugamento_da_alma, s, aco, ln, ponta),
             _pela_mesa_mais_fraca(flambagem_lateral_da_alma, s, destravado)]
    if par:
        todos.append(instabilidade_da_alma(s, aco, ponta, chapas))
    return _menor([x for x in todos if x is not None])


@dataclass(frozen=True)
class Reforco:
    """O que uma chapa de reforço ou um enrijecedor diagonal leva do cortante no painel ou da força das mesas, kN, ou por que não conta."""
    nome: str
    vrd: float = 0.0
    motivo: str = ""
    passos: tuple[Passo, ...] = ()


def chapa_de_reforco(h: float, t: float, aco: Aco, solda: float) -> tuple[float, tuple[Passo, ...]]:
    """5.7.7.2: o cortante de uma chapa paralela à alma, pela 5.4.3, com a altura `h` entre as mesas e sem enrijecedores (kv = 5,34). `solda`: kN/m do
    cordão da mesa menos soldada; o fluxo V/h da chapa passa por ele."""
    v = _cortante(h * t, h / t, 5.34, aco.fy, "5.4.3.1")
    return min(v.rd, solda * h), (Passo("VRd da chapa", v.rd, "kN", "5.4.3.1"), *((Passo("Solda nas mesas", solda * h, "kN", "6.2.5"),) if math.isfinite(solda) else ()))


def chapa_na_instabilidade(h: float, t: float, aco: Aco, faixa: float, solda: float, na_ponta: bool) -> tuple[float, tuple[Passo, ...]]:
    """5.7.6.4 (D-3922): o que uma chapa de reforço de altura `h` leva do par de forças que empurra as mesas: a placa da 5.7.6.2, sem passar do escoamento dela nem do
    cordão da mesa na `faixa`, m, em que a força se espalha. `solda`: kN/m."""
    placa, escoa, cordao = _instabilidade(t, h, aco, na_ponta), faixa * t * aco.fy / GAMA_A1 * KN, faixa * solda
    return min(placa, escoa, cordao), (Passo("Instabilidade da chapa", placa, "kN", "5.7.6.2"), Passo("Escoamento da chapa", escoa, "kN", "5.7.3"),
                                       *((Passo("Solda na mesa", cordao, "kN", "6.2.5"),) if math.isfinite(solda) else ()))


def _chapa_projetada(b: float, t: float, aco: Aco) -> Elemento:
    """A chapa que sai da alma: Tabela 4, grupo 4."""
    return Elemento("chapa", b, t, 1, 0.56 * math.sqrt(E / aco.fy), 0.22, 1.49)


def enrijecedor_diagonal(b: float, t: float, comprimento: float, cosseno: float, tw: float, aco: Aco, solda: float) -> tuple[float, tuple[Passo, ...]]:
    """5.7.7.3: o cortante de uma chapa do par diagonal. É a barra comprimida de uma treliça (5.3), que flamba para fora da alma em 0,75 do comprimento dela;
    a alma, já no limite, não entra na seção. `cosseno`: do ângulo com a altura do pilar; `solda`: kN de todo o cordão dela, metade para a força entrar e
    metade para sair."""
    area, inercia = b * t, t * ((tw / 2 + b) ** 3 - (tw / 2) ** 3) / 3
    chi = fator_chi(math.sqrt(area * aco.fy * (0.75 * comprimento) ** 2 / (math.pi ** 2 * E * inercia)))
    n = chi * _chapa_projetada(b, t, aco).largura_efetiva(chi, aco.fy) * t * aco.fy / GAMA_A1 * KN
    return min(n, solda / 2) * cosseno, (Passo("Nc,Rd da diagonal", n, "kN", "5.3"), Passo("cos θ", cosseno),
                                         *((Passo("Meia solda", solda / 2, "kN", "6.2.5"),) if math.isfinite(solda) else ()))


def cisalhamento_do_painel(s: SecaoAco, aco: Aco, fsd: float, nsd: float, enrijecedores: float = SEM_ENRIJECEDOR, reforcos: tuple[Reforco, ...] = ()) -> lig.Conferencia:
    """5.7.7. `fsd`: o cortante no painel, com o do pilar; `nsd`: a compressão no pilar, kN; `enrijecedores`: m, a distância entre os que fecham o painel. A
    redução pela normal vale também para os reforços, a favor da segurança (D-3419)."""
    v, npl = cortante_y(s, aco, enrijecedores), s.area * aco.fy * KN
    r = nsd / npl
    fator = 1.0 if r <= 0.4 else max(1.4 - r, 0.0)
    return lig.Conferencia("Cisalhamento do painel de alma", "5.7.7", abs(fsd), fator * (v.rd + sum(x.vrd for x in reforcos)), "kN", passos=(
        *v.passos, Passo("VRd", v.rd, "kN", "5.4.3.1"), *(p for x in reforcos if x.vrd for p in (*x.passos, Passo(x.nome, x.vrd, "kN", "5.7.7"))),
        Passo("NSd", nsd, "kN"), Passo("Npl", npl, "kN", "5.7.7.1"), Passo("Redução pela normal", fator, "", "5.7.7.1")))


def enrijecedor_do_painel(b: float, t: float, s: SecaoAco, aco: Aco, a: float) -> bool:
    """5.4.3.1.3-b e -c: se o par de enrijecedores de largura `b` e espessura `t` serve para contar a distância `a` entre eles em kv."""
    h = altura_plana(s)
    j = max(2.5 / (a / h) ** 2 - 2.0, 0.5)
    return b / t <= 0.56 * math.sqrt(E / aco.fy) and t * (2 * b + s.tw) ** 3 / 12 >= a * s.tw ** 3 * j


def medidas_do_enrijecedor(b: float, t: float, s: SecaoAco, bf: float, tf: float) -> tuple[lig.Conferencia, lig.Conferencia]:
    """5.7.9.5: (largura, espessura), mm. `bf` e `tf`: da mesa que traz a força; vale a maior entre ela e a do pilar, a que recebe (D-3416)."""
    return (lig.Conferencia("Largura mínima do enrijecedor", "5.7.9.5-a", 1000 * b, 1000 * (max(s.b, bf) / 3 - s.tw / 2), "mm", False),
            lig.Conferencia("Espessura mínima do enrijecedor", "5.7.9.5-b", 1000 * t, 1000 * max(s.tf / 2, tf / 2, b / 16), "mm", False))


def tracao_do_enrijecedor(b: float, contato: float, t: float, aco: Aco, forca: float) -> lig.Conferencia:
    """5.7.9.1, pela 5.2: uma chapa puxada pela mesa. `contato`: m, a largura soldada na mesa, já sem os recortes."""
    bruta, liquida = b * t * aco.fy / GAMA_A1 * KN, contato * t * aco.fu / GAMA_A2 * KN
    return lig.Conferencia("Tração do enrijecedor", "5.7.9.1", forca, min(bruta, liquida), "kN", passos=(
        Passo("Escoamento da seção bruta", bruta, "kN", "5.2.2"), Passo("Ruptura da seção ligada à mesa", liquida, "kN", "5.2.2")))


def compressao_do_enrijecedor(b: float, t: float, lados: int, s: SecaoAco, aco: Aco, forca: float, extremidade: bool) -> lig.Conferencia:
    """5.7.9.4: a coluna das chapas dos `lados` da alma com a faixa dela, de 25tw ou, na extremidade do pilar, 12tw, em volta do plano médio da alma. Leva a
    força inteira, porque a alma faz parte dela (D-3920). `aco`: o de menor fy entre o da chapa e o do pilar."""
    faixa, L = (12 if extremidade else 25) * s.tw, 0.75 * altura_plana(s)
    area = lados * b * t + faixa * s.tw
    inercia = lados * t * ((s.tw / 2 + b) ** 3 - (s.tw / 2) ** 3) / 3 + faixa * s.tw ** 3 / 12
    lambda0 = math.sqrt(area * aco.fy * L ** 2 / (math.pi ** 2 * E * inercia))
    chi = fator_chi(lambda0)
    efetiva = area - lados * (b - _chapa_projetada(b, t, aco).largura_efetiva(chi, aco.fy)) * t
    return lig.Conferencia("Compressão do enrijecedor com a faixa da alma", "5.7.9.4", forca, chi * efetiva * aco.fy / GAMA_A1 * KN, "kN", passos=(
        Passo("Faixa da alma", 1000 * faixa, "mm", "5.7.9.4"), Passo("0,75·h", 1000 * L, "mm", "5.7.9.4"), Passo("λ0", lambda0, "", "5.3.3.2"), Passo("χ", chi, "", "5.3.3.1"),
        Passo("Aef", efetiva * 1e4, "cm²", "5.3.4")))


def altura_do_enrijecedor(altura: float, s: SecaoAco, comprimida: bool, superados: tuple[str, ...] | None) -> lig.Conferencia:
    """5.7.9.1 a 5.7.9.3: metade da alma na tração; na compressão, 3/4 dela ou, na flambagem lateral e na instabilidade, ela toda. `superados`: os estados-limite
    que a força passa; None se não se sabe, e aí vale a alma toda."""
    if not comprimida:
        parte, item = 0.5, "5.7.9.1"
    elif superados is None or {"5.7.5", "5.7.6"} & set(superados):
        parte, item = 1.0, "5.7.9.3"
    else:
        parte, item = 0.75, "5.7.9.2"
    livre = 1000 * (s.h - 2 * s.tf)
    return lig.Conferencia("Altura mínima do enrijecedor", item, 1000 * altura, parte * livre - (3.0 if parte == 1.0 else 0.0), "mm", False)     # 3 mm: a folga de contato da D-3202
