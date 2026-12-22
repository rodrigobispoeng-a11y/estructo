"""V.13: calculadora de viga de concreto armado (D-289). Sem Qt.

Dimensionamento isolado de UMA seção a partir da seção transversal e dos esforços de cálculo na seção, sem apoios,
vãos, modelo ou solver: é a calculadora do menu «Calculadora», separada do cálculo das vigas do edifício (V.5).
Segue o modo «Informar Mk e Vk» do VigaCalc (`viga.calcular_flexao`, `calcular_cortante`, `calcular_els`), mas com os
esforços de CÁLCULO (Md, Vd, Td) e o momento de serviço frequente para a fissuração, todos dados pelo engenheiro.

NBR 6118:2023 com a Emenda 1 de 2026: flexão 17.2 (motor `flexao`), arranjo e espaçamentos 18.3.2.2 (`detalhamento`),
pele 17.3.5.2.3, cortante 17.4, torção 17.5 e 17.7 (`cortante`, `torcao`), fissuração 17.3.3 (`els`).
Unidades da entrada (ADR-0001): m, kN, kN·m; bitolas e agregado em mm. O resultado traz os objetos dos motores do
app como estão (cm, kN·cm, áreas em cm²); `d` sai em m.
Seção T com Md > 0 e Vd: ligação mesa-alma (18.3.7, `cortante.ligacao_mesa_alma`, D-1530).
Ainda não: torção repartida entre alma e abas da seção T (17.5.1.4.2).
"""
from __future__ import annotations

from dataclasses import dataclass, field

from estructo.vigas import cortante as ct
from estructo.vigas import detalhamento as dt
from estructo.vigas import els
from estructo.vigas import flexao as fx
from estructo.vigas import parametros as pm
from estructo.vigas import torcao as tc

CM = 100.0


def _n(v: float, casas: int = 2) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


@dataclass(frozen=True)
class DadosSecao:
    """Entrada da calculadora: seção, materiais, bitolas e esforços de cálculo na seção."""
    bw: float                          # m
    h: float                           # m
    fck: float                         # MPa
    md: float = 0.0                    # kN·m, com sinal (positivo traciona embaixo)
    vd: float = 0.0                    # kN
    td: float = 0.0                    # kN·m
    m_freq: float | None = None        # kN·m, serviço (combinação frequente), para a fissuração
    bf: float | None = None            # m, mesa da seção T (comprimida com Md > 0)
    hf: float | None = None            # m
    aco: str = "CA-50"
    aco_estribo: str = "CA-50"
    cobrimento: float = 0.03           # m
    phi: float = 16.0                  # mm, armadura tracionada
    phi_c: float = 12.5                # mm, armadura comprimida (As′)
    phi_estribo: float = 5.0           # mm
    phi_pele: float = 8.0              # mm
    brita: float = 19.0                # mm, dimensão máxima do agregado
    agregado: str = "granito"          # αE do módulo (8.2.8)
    caa: str = "II"                    # classe de agressividade: wk,lim (Tabela 13.4)
    modelo: str = ct.MODELO_I
    theta: float = 45.0                # graus, modelo II
    alpha: float = 90.0                # graus
    ramos: int = 2
    crit: pm.Criterios = pm.PADRAO


@dataclass
class ResultadoSecao:
    dados: DadosSecao
    flexao: fx.ResultadoFlexao | None            # None com Md = 0
    arranjo: dt.Arranjo | None                   # tracionadas
    arranjo_comp: dt.Arranjo | None              # As′
    verificacao: fx.ResultadoVerificacao | None  # com o d real do arranjo
    pele: dt.Pele | None
    cortante: ct.ResultadoCortante
    torcao: tc.ResultadoTorcao | None
    estribos: tc.Estribos
    fissuracao: els.Fissuracao | None
    avisos: list[str] = field(default_factory=list)
    ligacao: ct.LigacaoMesaAlma | None = None    # seção T com Md > 0 e Vd (18.3.7, D-1530)

    @property
    def d(self) -> float:
        """d real (m) do arranjo, ou o estimado sem flexão."""
        return self.cortante.d / CM

    @property
    def ok(self) -> bool:
        flex = self.flexao is None or (self.flexao.ok and self.verificacao.md <= self.verificacao.mrd * (1 + 1e-9))
        return (flex and self.cortante.ok and (self.torcao is None or self.torcao.ok)
                and (self.fissuracao is None or self.fissuracao.ok) and (self.ligacao is None or self.ligacao.ok))


def _camadas(arr: dt.Arranjo, h: float, tracao: bool) -> list[fx.Camada]:
    """Camadas do arranjo com profundidade a partir da fibra comprimida (cm) (`viga._camadas` do app)."""
    por_prof: dict[float, int] = {}
    for b in arr.barras:
        por_prof[round(b.prof, 6)] = por_prof.get(round(b.prof, 6), 0) + 1
    a1 = pm.area_barra(arr.phi)
    return [fx.Camada(k * a1, h - p if tracao else p) for p, k in por_prof.items()]


def _ligacao(ver: fx.ResultadoVerificacao, bw: float, bf: float, hf: float, vd: float, fywk: float,
             crit: pm.Criterios) -> ct.LigacaoMesaAlma:
    """Plano aba-alma da seção T comprimida em cima (18.3.7, D-1530).

    Fc é a compressão total do ELU (concreto + As′ comprimida); a parcela de uma aba é a do concreto nela: com o
    bloco dentro da mesa, Rc·b_aba/bf; com o bloco na alma, metade de Rc,abas (abas iguais)."""
    blk = ver.bloco
    f_aco = sum(cam.area * sg for cam, sg in zip(ver.camadas, ver.sigma) if sg > 0)
    b_aba = (bf - bw) / 2.0
    fc_aba = blk.r_abas / 2.0 if blk.na_alma else blk.rc * b_aba / bf
    return ct.ligacao_mesa_alma(abs(vd), ver.mrd, blk.rc + f_aco, fc_aba, b_aba, bf, hf, not blk.na_alma,
                                ver.conc, fywk, crit)


def calcular(dados: DadosSecao) -> ResultadoSecao:
    """Flexão (dimensionamento e verificação com o arranjo real), pele, cortante, torção, estribos e fissuração."""
    v, crit = dados, dados.crit
    if v.aco not in pm.ACOS or v.aco_estribo not in pm.ACOS:
        raise fx.ErroEntrada(f"Aço desconhecido: use {', '.join(pm.ACOS)}.")
    bw, h, c = v.bw * CM, v.h * CM, v.cobrimento * CM
    bf = None if v.bf is None else v.bf * CM
    hf = None if v.hf is None else v.hf * CM
    phit = v.phi_estribo
    fyk, fywk = pm.ACOS[v.aco], pm.ACOS[v.aco_estribo]
    conc, aco = fx.concreto(v.fck, crit), fx.aco(fyk, crit)
    avisos: list[str] = []

    # flexão: d′ estimado (c + Øt + Ø/2), dimensionamento, arranjo e verificação com o d real (viga.calcular_flexao)
    dl = c + phit / 10.0 + v.phi / 20.0
    dlc = c + phit / 10.0 + v.phi_c / 20.0
    r = arr_t = arr_c = ver = pele = None
    positivo = v.md >= 0
    sec = fx.secao(bw, h, bf, hf)
    if abs(v.md) > 1e-12:
        r = fx.dimensionar(bw=bw, h=h, d_linha=dl, d_linha_comp=dlc, fck=v.fck, fyk=fyk,
                           mk=v.md * CM / crit.gama_f, bf=bf, hf=hf, crit=crit)

        def arranjo(n: int, phi: float) -> dt.Arranjo:
            return dt.arranjar(n, phi, bw, c, phit, v.brita)

        arr_t = arranjo(dt.barras_para_area(r.as_adotada, v.phi), v.phi)
        arr_c = arranjo(dt.barras_para_area(r.as_comp, v.phi_c), v.phi_c) if r.armadura_dupla else None
        camadas = _camadas(arr_t, h, True) + (_camadas(arr_c, h, False) if arr_c else [])
        if arr_c and arr_t.prof_cg + arr_c.prof_cg >= h:
            raise fx.ErroEntrada("As camadas de As e As′ se sobrepõem: a altura não comporta o arranjo.")
        ver = fx.verificar(sec, camadas, conc, aco, positivo=positivo, mk=v.md * CM / crit.gama_f, crit=crit)
        avisos += r.avisos + ver.avisos
        for arr, nome in ((arr_t, "As"), (arr_c, "As′")):
            if arr and arr.n and arr.ah < arr.ah_min - 1e-9:
                avisos.append(f"Espaçamento livre de {nome} ({_n(arr.ah)} cm) menor que ah,mín = {_n(arr.ah_min)} cm "
                              "(18.3.2.2).")
        area_pele = dt.armadura_pele(bw, h)
        if area_pele is not None:                     # entre as camadas mais próximas da meia altura (viga._pele)
            ys = [h - b.prof if positivo else b.prof for b in arr_t.barras]
            if arr_c:
                ys += [b.prof if positivo else h - b.prof for b in arr_c.barras]
            borda = c + phit / 10.0 + v.phi_pele / 20.0
            cima, baixo = [y for y in ys if y < h / 2], [y for y in ys if y >= h / 2]
            pele = dt.armar_pele(area_pele, v.phi_pele, bw, c, phit, max(cima) if cima else borda,
                                 min(baixo) if baixo else h - borda)
    d = ver.d if ver is not None else h - dl

    # cortante, torção e estribos (viga.calcular_cortante, seção retangular da alma)
    theta = 45.0 if v.modelo == ct.MODELO_I else v.theta
    cort = ct.dimensionar(bw, d, conc, abs(v.vd), v.modelo, theta, v.alpha, fywk, crit)
    tor = None
    if abs(v.td) > 1e-12:
        c1 = c + phit / 10.0 + v.phi / 20.0
        tor = tc.dimensionar(bw, h, conc, abs(v.td) * CM, cort.theta, c1, None, cort, fywk, crit)
        avisos += tor.avisos
    est = tc.estribos(cort, tor, phit, v.ramos, c)
    avisos += cort.avisos
    if est.phi > est.phi_max + 1e-9:
        avisos.append(f"Estribo Ø{est.phi:g} maior que bw/10 = {est.phi_max:.1f} mm (18.3.3.2).")
    if est.s < 7.0:
        avisos.append(f"Espaçamento dos estribos de {_n(est.s, 1)} cm, pequeno para a passagem do vibrador: aumente "
                      "o diâmetro ou os ramos do estribo.")
    if bf is not None and abs(v.td) > 1e-12:
        avisos.append("Seção T: a torção foi toda para a alma (a favor da segurança); a repartição entre alma e abas "
                      "(17.5.1.4.2) ainda não é verificada.")
    lig = None
    if (ver is not None and positivo and sec.tipo == pm.SECAO_T and abs(v.vd) > 1e-12
            and ver.mrd > 0 and ver.bloco.rc > 0):
        lig = _ligacao(ver, bw, bf, hf, v.vd, fywk, crit)
        if not lig.ok:
            avisos.append(f"Ligação mesa-alma: τsd = {_n(lig.tau_sd * 10)} MPa maior que τRd2 = "
                          f"{_n(lig.tau_rd2 * 10)} MPa no plano aba-alma (18.3.7): aumente hf ou a seção.")
        elif not lig.usa_minima:
            avisos.append(f"Ligação mesa-alma: armadura transversal na mesa de {_n(lig.asf * CM)} cm²/m, acima da "
                          f"mínima de {_n(lig.asf_min * CM)} cm²/m (18.3.7).")
    if est.st > est.st_max + 1e-9:
        avisos.append(f"Distância entre ramos {est.st:.1f} cm maior que st,máx = {est.st_max:.1f} cm (18.3.3.2): "
                      "aumente o número de ramos.")

    # fissuração com o momento de serviço frequente (viga.calcular_els; flecha não: é da grelha, D-287)
    fiss = None
    if v.m_freq is not None and arr_t is None:
        avisos.append("Sem Md não há armadura de flexão: a fissuração não foi verificada.")
    if v.m_freq is not None and arr_t is not None:
        if (v.m_freq >= 0) != positivo and abs(v.m_freq) > 1e-12:
            raise fx.ErroEntrada("O momento de serviço deve ter o mesmo sinal de Md.")
        mod = els.modulo(v.fck, v.agregado)
        es = crit.es / 10.0
        as_c = arr_c.area if arr_c and arr_c.n else 0.0
        profs = [b.prof for b in arr_t.barras]
        arm = els.Armadura(arr_t.area, h - arr_t.prof_cg, as_c, arr_c.prof_cg if as_c else 0.0, arr_t.phi,
                           max(profs), h - min(profs))
        fiss = els.fissuracao(sec, positivo, arm, v.m_freq * CM, conc, es / (mod.ecs / 10.0), es,
                              els.ETA1[v.aco], els.CAA[v.caa], crit.wk_maior)
    return ResultadoSecao(v, r, arr_t, arr_c, ver, pele, cort, tor, est, fiss, avisos, lig)
