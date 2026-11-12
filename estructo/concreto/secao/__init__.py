"""Núcleo de seção de concreto armado (ADR-0011, Fase U).

Seção qualquer (polígonos com furos e barras pontuais), materiais da NBR 6118 e integração dos esforços de um
plano de deformação. Serve aos pilares, às estacas, ao arranque nos blocos e, depois, às vigas em flexão composta.

Convenção interna do núcleo (a conversão para os eixos do pórtico acontece na borda, U.9, D-234):
- coordenadas x, y no plano da seção, em m;
- deformação e tensão positivas na compressão; ε(x, y) = ε0 + φx·y + φy·x;
- N = ∫σ dA (positivo comprimindo), Mx = ∫σ·y dA, My = ∫σ·x dA (kN e kN·m): compressão do lado +y dá Mx > 0.
"""
from estructo.concreto.secao.materiais import Aco, Concreto
from estructo.concreto.secao.geometria import Barra, SecaoConcreto
from estructo.concreto.secao.integracao import Esforcos, PlanoDeformacao, esforcos, esforcos_por_fibras

__all__ = ["Aco", "Barra", "Concreto", "Esforcos", "PlanoDeformacao", "SecaoConcreto", "esforcos",
           "esforcos_por_fibras"]
