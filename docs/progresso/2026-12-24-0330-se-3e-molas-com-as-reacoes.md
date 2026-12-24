## 24/12/2026 — SE.3e: molas das estacas com as reações do pórtico

- Fundação discretizada: depois de carregado, o pórtico dá a reação de cada bloco e as molas são refeitas com ela (critério
  `portico_molas_iteracoes`, uma volta por padrão, como no programa de referência; 0 volta à carga admissível). Vale também na estabilidade.
- Fatores sobre o CRV e o CRH: do pórtico, mínimo e máximo. `envoltoria_das_estacas` resolve os dois modelos e dá os esforços extremos.
- A carga usada em cada bloco fica nos parâmetros do pórtico e no aviso da Central.
- Só muda resultado com a fundação discretizada ligada, que segue desligada por padrão.
- Dúvida D-2797: o carregamento da normal e os momentos do bloco. Pendente: tela (SE.7).
