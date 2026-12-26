"""Capturas do núcleo 2D (P.1c, ADR-0007): snaps, ortogonal, sistema local e entrada digitada, sem saber o que se
desenha. As regras geométricas estão no domínio (`estructo.geometria.snaps`); aqui ficam o estado da vista e a
conversão das unidades da tela.

- Snaps: os modos ligados (`snaps_ligados`), o raio em pixels (`raio_snap_px`) e as linhas adquiridas (J.19: Extensão,
  Paralelo e Interseção aparente guardam a linha tocada).
- Ortogonal: trava em 0° e 90° ou, com o sistema local, no ângulo do usuário e nesse ângulo + 90°.
- Entrada digitada (J.15f): distância, "x;y" (da referência ou do ponto base), "@dx;dy", "#x;y" (absoluta) ou
  "r<ângulo". Comprimentos na unidade de coordenada da tela (cm por padrão, pedido de 10/11/2026 00h15), ângulo
  digitado em graus. Com as coordenadas compartilhadas (J.19c), o valor digitado está no sistema da arquitetura.
"""
from __future__ import annotations

import math

from estructo import unidades as un
from estructo.geometria import snaps as sn

RAIO_SNAP_PX = 10


class CapturaNucleo:
    """Métodos de captura da `VistaDesenho2D` (mistura). Precisa de `self._escala` (px por metro)."""
    snaps_ligados: set = frozenset()
    raio_snap_px: int = RAIO_SNAP_PX               # J.19: a caixa de configuração das capturas o muda
    linhas_adquiridas: tuple = ()
    sistema_local = False                          # ortogonal no ângulo do usuário (senão 0° e 90°)
    angulo_local = 0.0                             # graus, anti-horário a partir do x
    coordenadas_compartilhadas = False             # J.19c: barra na coordenada da arquitetura
    referencial = None                             # J.19c: transformação global (origem compartilhada)

    def snaps_ativos(self) -> set[str]:
        return set(self.snaps_ligados)

    def angulo_ortogonal(self) -> float:
        """Ângulo (rad) do eixo x da cruz do ortogonal: o do sistema local, ou 0 (0° e 90°, o padrão)."""
        return math.radians(self.angulo_local) if self.sistema_local else 0.0

    def capturar(self, cursor, refs, base=None, ativos=None):
        """Ponto (m) e snap do cursor sobre as referências: adquire a linha tocada quando um modo que usa linhas
        adquiridas está ligado e resolve pelo raio da vista. Sem snap, o próprio cursor."""
        ativos = self.snaps_ativos() if ativos is None else ativos
        raio = self.raio_snap_px / self._escala
        if {"Extensão", "Paralelo", "Interseção aparente"} & ativos:   # J.19: a linha tocada fica adquirida
            self.linhas_adquiridas = sn.adquirir(cursor, refs, raio, self.linhas_adquiridas)
        snap = sn.resolver(cursor, refs, raio, base, ativos, self.angulo_ortogonal(), self.linhas_adquiridas)
        return (snap.ponto if snap else cursor), snap

    # --- entrada digitada ---------------------------------------------------------------------------------------
    @staticmethod
    def entrada_em_metros(entrada):
        """A entrada lida (`sn.ler_entrada`) com os comprimentos da unidade de coordenada da tela em metros; o ângulo
        polar não muda (já vem em radianos de `ler_entrada`)."""
        unidade = un.unidade_de_apresentacao("coordenada")       # 10/11/2026: cm por padrão
        m = lambda v: un.para_interna(v, "coordenada", unidade)   # noqa: E731
        tipo, valor = entrada
        if tipo == "distancia":
            return tipo, m(valor)
        if tipo in ("relativo", "absoluto", "coordenada"):
            return tipo, (m(valor[0]), m(valor[1]))
        return tipo, (m(valor[0]), valor[1])

    def _entrada_no_modelo(self, entrada, base):
        """J.19c (revisor): com a barra na compartilhada, o valor digitado está no sistema da arquitetura. As
        coordenadas absolutas (#x;y, e x;y sem ponto base) passam pela `interna`; os deslocamentos (@dx;dy, x;y a partir
        da base) giram de −θ; o ângulo polar perde θ. A distância pura não muda."""
        if not self.coordenadas_compartilhadas or self.referencial.identidade:
            return entrada
        tipo, valor = entrada
        r = self.referencial
        if tipo == "absoluto" or (tipo == "coordenada" and base is None):
            return tipo, r.interna(valor)
        if tipo in ("relativo", "coordenada"):
            c, s_ = math.cos(r.rotacao), math.sin(r.rotacao)
            return tipo, (c * valor[0] + s_ * valor[1], -s_ * valor[0] + c * valor[1])
        if tipo == "polar":
            return tipo, (valor[0], valor[1] - r.rotacao)
        return entrada

    def ponto_da_entrada(self, entrada_em_metros, base, cursor):
        """O ponto (m) da entrada já em metros, a partir da base (ponto de referência) e na direção do cursor (para a
        distância pura). ValueError quando não dá ponto (distância sem base, por exemplo)."""
        return sn.ponto_digitado(self._entrada_no_modelo(entrada_em_metros, base), base, cursor)

    # --- leituras ------------------------------------------------------------------------------------------------
    @staticmethod
    def leitura_relativa(ref, ponto) -> tuple[float, float, float, float]:
        """(DIST, DX, DY, ANG em graus de 0 a 360, anti-horário a partir de +x) do ponto de referência ao ponto."""
        dx, dy = ponto[0] - ref[0], ponto[1] - ref[1]
        ang = math.degrees(math.atan2(dy, dx)) % 360.0 if math.hypot(dx, dy) > 1e-12 else 0.0
        return math.hypot(dx, dy), dx, dy, ang

    @staticmethod
    def _formatar(valor: float) -> str:
        unidade = un.unidade_de_apresentacao("comprimento")
        return un.formatar_numero(un.de_interna(valor, "comprimento", unidade), un.casas_de_apresentacao("comprimento", 2))

    @staticmethod
    def _formatar_coordenada(valor: float) -> str:
        """Coordenadas e distâncias do modelador (pedido de 10/11/2026 00h15: em cm por padrão)."""
        unidade = un.unidade_de_apresentacao("coordenada")
        return un.formatar_numero(un.de_interna(valor, "coordenada", unidade), un.casas_de_apresentacao("coordenada", 1))
