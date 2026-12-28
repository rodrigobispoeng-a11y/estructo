## 26/12/2026 — MET.29m: banzo ou pilar em tubo no nó de treliça

- O nó de treliça com a chapa soldada num banzo ou pilar em tubo redondo, quadrado ou retangular entra em «Ligações do projeto», é calculado e vai ao 3D. Antes ficava fora da lista, com o motivo.
- Conferências novas da parede do tubo, em `aco/parede_do_tubo.py`: flexão sob a chapa (EN 1993-1-8, com o γa1 da NBR 8800), punção na ponta da chapa e os limites de esbeltez, proporção e espessura da chapa
  (D-3522). A malha confere também as tensões na parede, os cordões e a flambagem.
- A compressão que já corre no tubo diminui a parede. Nas ligações do projeto ela vem do pórtico, com o maior valor de N e M junto do nó; na calculadora é o campo «Compressão no tubo».
- «Ajustar até passar» alonga a chapa soldada quando a parede reprova, e avisa quando só trocando o tubo resolve.
- Uma diagonal em tubo ligada a um nó não vira mais apoio das vizinhas na lista.
- O detalhe em DXF do tubo redondo sai com o contorno, sem as arestas das faces da malha.
- Testes em `test_banzo_em_tubo_met29m.py` (charneiras plásticas, conta à mão e colapso da malha) e `test_banzo_em_tubo_no_projeto_met29m.py`. Capturas: `docs/capturas/met29m-*.png`.
- Revisão independente: a escolha das combinações podia deixar de fora a que mais carrega a parede (91 % em vez de 110 % no exemplo). Agora entram os extremos do conjunto
  das combinações, o que vale para qualquer nó, com teste sorteado. Entraram também a classe do tubo
  comprimido, o limite d/t de 10, a redução do aço acima de 355 MPa na punção e a compressão do tubo que muda de perfil com esforços digitados.
- Pendências: motivo mais claro na lista quando o banzo é de uma cantoneira ou U e o montante é tubo; chapas dos dois lados do tubo na mesma conta, nó na ponta do banzo, conferência com a NBR 16239 (falta na pasta de normas) e o desenho do detalhe, que espera a referência do Eng. Rodrigo.
