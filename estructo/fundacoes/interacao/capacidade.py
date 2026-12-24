"""SE.2: capacidade de carga dos elementos da interação solo-estrutura: estaca, base rasa (sapata, radier) e base do tubulão.
Sem Qt.

Estaca: Aoki e Velloso (padrão) ou Décourt e Quaresma, um só método por vez, com o coeficiente global 2,0 (NBR 6122:2022, 8.2.1.2);
F1 e F2 por tipo de estaca, os do padrão do programa de referência (em parte de Monteiro, 1997; D-2792). Valem a menor entre a carga do solo, a do concreto e a do catálogo, quando informada.
Base: σadm = N/5 kgf/cm², Teixeira (1996) ou equação geral da capacidade de carga com FS = 3,0 (`sapatacalc.admissivel`).
Vento como ação variável principal: +15 % na tensão da base (NBR 6122:2022, 6.3.2, com FS ≥ 1,6); nas estacas, sem majoração por
padrão (D-201), com o fator como parâmetro.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

from estructo.fundacoes import kv_nspt
from estructo.fundacoes import molas as fm
from estructo.fundacoes.estacas import calculadora as ce
from estructo.fundacoes.estacas.fundacalc import parametros as pm
from estructo.fundacoes.interacao import profundas, rasas
from estructo.fundacoes.interacao.perfis import Perfil
from estructo.fundacoes.sapatas.sapatacalc import admissivel

FATOR_VENTO_BASE, FATOR_VENTO_ESTACA = 1.15, 1.0
GRANDE_DIAMETRO = 0.60                   # m: escavada com F1 e F2 de grande diâmetro
RECALQUE_LIMITE = 0.020                  # m, o do FundaCalc para estacas
F1_F2 = {pm.HELICE: (3.0, 3.8), pm.ESC_SECO: (3.0, 6.0), pm.ESC_FLUIDO: (3.5, 4.5), pm.RAIZ: (2.2, 2.4), pm.STRAUSS: (4.2, 3.9),
         pm.FRANKI: (2.3, 3.0), pm.PM_QUADRADA: (2.5, 3.5), pm.PM_CIRCULAR: (2.5, 3.5)}
F1_F2_GRANDE = (3.5, 7.0)
EQUACAO_GERAL = "equação geral (FS 3)"
REGRAS_DA_BASE = (kv_nspt.N5, kv_nspt.TEIXEIRA, EQUACAO_GERAL)


def parametros(diametro: float, metodo: str = pm.AOKI, fs: float = 2.0) -> pm.Parametros:
    """Os critérios do FundaCalc com o método e os coeficientes desta frente, para `estaca` e para as molas de
    `profundas.estacas_do_grupo` (`par`)."""
    if metodo not in (pm.AOKI, pm.DECOURT):
        raise ValueError(f"Método de capacidade de carga desconhecido: {metodo}.")
    if fs < 1.0:
        raise ValueError("O coeficiente de segurança global não pode ser menor que 1.")
    par = pm.Parametros(fs_global=fs, usar_fs_decourt=False, usar_teixeira=False, criterio_final=metodo)
    for t, (f1, f2) in F1_F2.items():
        if t == pm.ESC_SECO and diametro >= GRANDE_DIAMETRO - 1e-9:
            f1, f2 = F1_F2_GRANDE
        par.tipos[t].update(F1=f1, F2=f2, F1_auto=False)
    return par


@dataclass(frozen=True)
class CapacidadeEstaca:
    ponta: float                         # kN, na ruptura
    atrito: float                        # kN, na ruptura
    solo: float                          # kN, admissível
    concreto: float                      # kN, admissível
    catalogo: float | None               # kN, carga máxima do tipo e diâmetro
    tracao: float                        # kN, admissível, só o atrito
    metodo: str
    avisos: tuple[str, ...] = ()

    @property
    def admissivel(self) -> float:
        return min(v for v in (self.solo, self.concreto, self.catalogo) if v is not None)

    @property
    def governa(self) -> str:
        return min((v, n) for v, n in ((self.solo, "solo"), (self.concreto, "concreto"), (self.catalogo, "catálogo"))
                   if v is not None)[1]


def estaca(perfil: Perfil, tipo: str, diametro: float, topo: float, comprimento: float, *, fck: float | None = None,
           metodo: str = pm.AOKI, fs: float = 2.0, catalogo: float | None = None,
           par: pm.Parametros | None = None) -> CapacidadeEstaca:
    """Carga admissível da estaca isolada. `catalogo` (kN): carga máxima do tipo e diâmetro, quando o projetista a informa. `par`
    vale no lugar de `metodo` e `fs`; com o critério da média, ValueError."""
    profundas.conferir_topo(topo)
    if catalogo is not None and catalogo <= 0.0:
        raise ValueError("A carga máxima de catálogo deve ser maior que zero.")
    par = par or parametros(diametro, metodo, fs)
    r = ce.calcular(profundas.dados_da_estaca(perfil, tipo, diametro, topo, comprimento, fck), par)
    if par.criterio_final == pm.MEDIA:
        raise ValueError("A capacidade de carga usa um método por vez: escolha o método no lugar da média.")
    metodos = {pm.AOKI: r.aoki, pm.DECOURT: r.decourt, pm.TEIXEIRA: r.teixeira}
    nome = r.metodo_unico or min((m.padm, n) for n, m in metodos.items() if m is not None)[1]
    m = metodos[nome]
    avisos = [a for a in r.avisos if not any(a.startswith(f"{outro}:") for outro in metodos if outro != nome)]
    curta = fm.aviso_sondagem_curta(max(c.base for c in perfil.camadas), r.estaca.ponta, r.geometria.d)
    if curta:
        avisos.append(curta)
    if nome == pm.AOKI and tipo == pm.STRAUSS and par.tipos[tipo]["F2"] < 5.0:
        avisos.append("Strauss com F2 = 3,9: atrito 54 % maior que o da escavada; o coeficiente foi calibrado com outra tabela de K e α")
    return CapacidadeEstaca(m.Rp, m.Rl, m.padm, r.estrutural.padm, catalogo, r.tracao.padm, nome, tuple(avisos))


@dataclass(frozen=True)
class CapacidadeBase:
    tensao: float                        # kPa, admissível
    regra: str
    memoria: str = ""
    avisos: tuple[str, ...] = ()


def _furo(perfil: Perfil) -> dict:
    """O furo no formato da sondagem do SapataCalc, que lê N inteiro e no máximo até o fim das camadas."""
    camadas = [{"top": c.topo, "bottom": c.base, "type": c.solo, "description": ""} for c in perfil.camadas]
    return {"name": perfil.nome, "source": "", "water_depth": perfil.nivel_agua, "dry": False, "layers": camadas,
            "nspt": [[z, math.floor(n + 0.5)] for z, n in sorted(perfil.spt)]}


def base(perfil: Perfil, b: float, l: float, prof: float, regra: str = kv_nspt.N5, tensao: float | None = None) -> CapacidadeBase:
    """Tensão admissível da base b × l (m) na profundidade `prof` (m). `tensao` (kPa) digitada vale no lugar da sondagem."""
    if min(b, l) <= 0.0 or prof < 0.0:
        raise ValueError("Informe os lados da base e a profundidade.")
    if tensao is not None:
        if tensao <= 0.0:
            raise ValueError("A tensão admissível informada deve ser maior que zero.")
        return CapacidadeBase(tensao, "digitada")
    if regra == EQUACAO_GERAL:
        r, avisos = admissivel.tensao_admissivel(_furo(perfil), prof, b, l)
        if r is None:
            raise ValueError(avisos[0])
        return CapacidadeBase(r["sigma"], regra, r["texto"], tuple(avisos))
    if regra not in REGRAS_DA_BASE:
        raise ValueError(f"Regra de tensão admissível desconhecida: {regra}.")
    n, solo = rasas.no_bulbo(perfil, prof, b, l)
    if solo in pm.ROCHAS:
        raise ValueError(f"A base fica em {solo.lower()}: informe a tensão admissível.")
    avisos = []
    fim, bulbo = max(c.base for c in perfil.camadas), prof + fm.BULBO * min(b, l)
    if fim < bulbo - 1e-6:
        avisos.append(f"a {perfil.nome} termina a {fm._n(fim, 2)} m e o bulbo da base vai até {fm._n(bulbo, 2)} m")
    if regra == kv_nspt.TEIXEIRA and not kv_nspt.N_MIN_TEIXEIRA <= n <= kv_nspt.N_MAX_TEIXEIRA:
        avisos.append("N médio fora da faixa de Teixeira (5 a 20): correlação extrapolada")
    return CapacidadeBase(kv_nspt.tensao_admissivel_nspt(n, regra), regra, f"N médio = {fm._n(n, 1)}, {solo}", tuple(avisos))


def base_do_tubulao(perfil: Perfil, diametro: float, prof: float, regra: str = kv_nspt.N5, tensao: float | None = None) -> CapacidadeBase:
    """A do quadrado de mesma área. O fuste não ajuda: atrito desprezado."""
    lado = rasas.lado_equivalente(diametro)
    return base(perfil, lado, lado, prof, regra, tensao)


@dataclass(frozen=True)
class Verificacao:
    carga: float                         # solicitação ÷ admissível, com o fator do vento
    recalque: float                      # recalque ÷ limite

    @property
    def atende(self) -> bool:
        return max(self.carga, self.recalque) <= 1.0 + 1e-9


def verificar_estaca(cap: CapacidadeEstaca, carga: float, recalque: float = 0.0, *, vento: bool = False,
                     fator_vento: float = FATOR_VENTO_ESTACA, limite: float = RECALQUE_LIMITE) -> Verificacao:
    """`carga` característica (kN, compressão positiva) e `recalque` (m) da cabeça. O fator do vento vale só para a carga do solo: a
    do concreto já é a de cálculo ÷ γf e a do catálogo é um teto."""
    f = fator_vento if vento else 1.0
    if carga < 0.0:
        return Verificacao(-carga / (cap.tracao * f) if cap.tracao > 0.0 else math.inf, recalque / limite)
    admissivel = replace(cap, solo=cap.solo * f).admissivel
    return Verificacao(carga / admissivel if admissivel > 0.0 else math.inf if carga else 0.0, recalque / limite)


def verificar_base(cap: CapacidadeBase, pressao: float, recalque: float = 0.0, *, vento: bool = False,
                   fator_vento: float = FATOR_VENTO_BASE, limite: float = RECALQUE_LIMITE) -> Verificacao:
    """`pressao`: a maior da base (kPa, característica), com o peso próprio."""
    if pressao < 0.0:
        raise ValueError("Pressão negativa: a base levanta; refaça o equilíbrio só com a área comprimida.")
    return Verificacao(pressao / (cap.tensao * (fator_vento if vento else 1.0)), recalque / limite)
