## 06/12/2026 — IU.F25: superfície de interação do pilar numa linha de cálculo

Rodada com a vigia de travamentos (pedido do Eng. Rodrigo, 06/12): ao abrir a vista de interação N-Mx-My (calculadora
de pilar e pilares do edifício), a superfície de 64 × 51 ruínas era calculada na linha da interface (~1,5 s de tela
parada, em `elu.superficie_interacao`).

- `VisualizadorInteracao` calcula `vista.cena_interacao` em `em_segundo_plano.executar` («Interação N-Mx-My»), com a
  mesma chamada e os mesmos parâmetros: a cena é a mesma.
- Vigia: a travada de ~1,5 s ao abrir a interação some (calculadora de pilar sem registro acima de 0,3 s).
- Sem mudança de desenho nem de cálculo. Testes da vista de interação e da calculadora de pilar passando.
