## 12/12/2026 — IU.F59 (MS.5c) e IU.F60 (MS.5d): figuras das vigas e conferência do modelador em segundo plano

Frente «Modelador sem travar» (meta: todo comando < 100 ms na OBRA-7 com o 3D aberto).

## O que mudou

- IU.F59: recorte de cada viga da planta (Clipper, lascas, fendas, espinhos) guardado pelo valor das faixas e dos
  cortes (`planta._recorte_da_viga`); caixas dos pilares uma vez por planta (encontros, apoios e marcas das vigas);
  apoios do título e lajes das faces rentes triados pela caixa com a folga de `ponto_no_poligono`; faixas das vigas
  reaproveitadas entre os dois laços de `_figuras_vigas`.
- IU.F60, decisão do Eng. Rodrigo (cartão de 12/12/2026, «Como o TQS, em segundo plano»; «a central de avisos deve
  mostrar esses erros graves que impediriam o processamento, mas ela não precisa ser instantânea»):
  `Historico.conferir_depois` (a janela liga) faz o comando do usuário conferir só os elementos que cria ou altera
  (`_erros_dos_elementos`: conferência própria e nome repetido). A validação do projeto inteiro, a lista de
  ocorrências e os marcadores vêm 250 ms depois, com a tela parada (`JanelaPrincipal._conferencia_adiada`). O erro
  grave bloqueia o processamento, não a edição. O comando da IA mantém a recusa completa. Os testes antigos da janela
  ficam no modo de antes (`ESTRUCTO_CONFERIR_NO_COMANDO=1` em tests/conftest.py).

## Medidas (OBRA-7, janela xvfb, 3D aberto)

- planta.aplicar fora da tela: 212 → 164 ms (`_figuras_vigas` 55 → 31 ms).
- mover pilar: 440 → 383 ms (IU.F59) → 254 ms (IU.F60); `Historico.executar` 160 → 42 ms.
- Ctrl+Z: 203 → 156 ms.

## Conferência

IU.F59: problemas, marcadores e figuras de todas as plantas iguais à main em 7 obras × 2 sequências de 14 comandos.
O X dos vazios recortado só pelas faces perto mudava 12 % dos X: descartado. IU.F60: tests/test_conferencia_adiada_ms5d.py.

## Pendências

Redesenho da planta ~157 ms (X dos vazios ~30, cargas ~18, desenhos ~18, figuras ~13, vigas ~31); depois troca de
pavimento (MS.6) e abrir (MS.7).
