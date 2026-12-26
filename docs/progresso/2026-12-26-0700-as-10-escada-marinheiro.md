## 26/12/2026 — AS.10: escada marinheiro

- Macro «Escada marinheiro» (`estructo/modelo/macros_marinheiro.py`): montantes, degraus, gaiola, pé chumbado e fixação na parede, nas vigas e longarinas ou num
  pilar com travessa em U. Limites do painel pela NR-12, Anexo III (D-3710). Ela se refaz quando o perfil que a segura muda.
- Verificação (`estructo/aco/marinheiro.py`): pórtico espacial só dela, com uma pessoa em cada degrau, a mão no alto dos montantes e as cargas de ensaio da
  gaiola (D-3711 e D-3713). Relatório «Perfis de aço»: grupo «Escadas marinheiro».
- Peso próprio nos pilares, vigas e barras de apoio; na parede, aviso com o valor (D-3712).
- Barra chata nas listas com o comprimento desenvolvido, fora do corte de chapa.
- Comando `metalica.escada_marinheiro` no grupo «Aço» e na vista de trabalho.

- Revisão independente, 1ª rodada: reprovado. Corrigidos a solda do braço no montante, a parede do montante (sem conta antes), o giro da travessa nos parafusos, o apoio
  das mãos perto do topo e o peso da escada copiada para outro pilar. O montante de partida passou a TQ 60 × 3,75.
- 2ª rodada: os cinco pontos conferidos; faltava a mesma regra da solda no degrau em tubo quadrado, corrigida com teste. O peso das escadas passou a ser lido uma vez
  por processamento.
- 3ª rodada: reprovado pelo degrau redondo que passa da face plana do montante, com solda contada a mais. A macro passou a recusar essa combinação, com teste.

As três rodadas acabaram e a última correção só tem o teste: o item fica aberto no roadmap até o aceite.
Pendências: AS.10b (helicoidal) e AS.10c (força de quem sobe no perfil que segura a escada).
- Conferência das fórmulas da parede do montante (EN 1993-1-8, 7.5.2) no guia da Tata Steel; só a força axial tem exemplo publicado que as confira. Sem exemplo para o
  momento, a parede do montante não diz mais «atende»: reprova, ou sai como não verificada, com o número no aviso (D-3712).
- 4ª revisão, só das últimas correções: aprovado. Ajustados o aviso da parede quando outra conta dela reprova e o 1,10 na D-3712.
- Ok visual do Eng. Rodrigo em 26/12/2026; item marcado no roadmap.
