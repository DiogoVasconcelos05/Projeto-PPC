## Setup do Benchmark

O benchmark utiliza duas máquinas físicas ligadas à mesma rede local, com **WSL2 Ubuntu** na máquina principal. Esta configuração permite simular uma arquitetura de backend em que a API principal depende de um serviço externo, evitando que ambos os serviços partilhem os mesmos recursos de hardware.

### 1. Máquina principal — WSL2 Ubuntu

A máquina principal executa:
- As implementações da API principal em Go, Rust e Java.
- A ferramenta `oha`, responsável por gerar os pedidos HTTP concorrentes.
- Os scripts de benchmark e monitorização de recursos.

Para instalar os pacotes necessários do Ubuntu:

```bash
sudo apt update
sudo apt install -y build-essential cmake pkg-config libssl-dev curl python3 golang-go openjdk-21-jdk
```

Instalar e configurar Rust:

```bash
curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh
source "$HOME/.cargo/env"
rustup toolchain install stable
rustup default stable
```

Instalar a ferramenta de geração de carga:

```bash
cargo install oha
```

### 2. Segunda máquina — API secundária

A segunda máquina executa exclusivamente a API secundária, implementada em Go. Este serviço simula uma dependência externa da API principal: recebe pedidos HTTP e introduz um atraso de 20 ms antes de devolver uma resposta.

É necessário ter o Go instalado nesta máquina.

Clonar o repositório e inicializar o módulo, caso ainda não esteja configurado:

```bash
go mod init secondary-api
```

Iniciar o serviço:

```bash
go run main.go
```

A API fica disponível na porta `8081`, no endpoint `/delay`.

A segunda máquina deve:
- Estar ligada à mesma rede local que a máquina principal.
- Ter o endereço IP local configurado corretamente no URL utilizado pelas três implementações da API principal.
- Permitir ligações TCP de entrada na porta `8081` através da firewall.

No ambiente utilizado, o endereço da API secundária é:

```text
http://192.168.1.241:8081/delay
```

Se o endereço IP da segunda máquina mudar, é necessário atualizar o URL nas três implementações da API principal.

### 3. Executar o benchmark

Antes de iniciar o benchmark, confirmar que a API secundária está em execução e acessível a partir da máquina principal.

Na máquina principal, executar:

```bash
bash scripts/run_benchmarks.sh
```

O script compila e inicia automaticamente as implementações da API principal, executa os testes para os diferentes níveis de concorrência e recolhe as métricas de desempenho e utilização de recursos.

Os resultados são guardados numa pasta criada automaticamente, identificada pela data e hora da execução.

### 4. Gerar gráficos e análise estatística

Depois de executar o benchmark, instale as dependências Python necessárias:

```bash
python3 -m pip install numpy pandas matplotlib seaborn scipy scikit-posthocs
```

Na raiz do repositório, indique a pasta criada pelo benchmark e execute os scripts:

```bash
RESULTS_DIR="results_YYYYMMDD_HHMMSS" # Substitua pelo nome da pasta gerada

python3 scripts/generate_plots.py "$RESULTS_DIR/summary_results.csv"
python3 scripts/statistical_analysis.py "$RESULTS_DIR/summary_results.csv"
```

O script de gráficos cria a pasta `plots_output/` no diretório atual, com quatro figuras PDF: throughput, latência, memória RSS e eficiência de CPU. A análise estatística cria `statistical_output/` na raiz do repositório, com ficheiros CSV para estatísticas descritivas, testes de Kruskal-Wallis e comparações post-hoc de Dunn com correção de Holm.

A análise estatística valida os dados antes de os processar: espera 10 execuções para cada linguagem (Rust, Go e Java) e nível de concorrência (10, 100 e 1000), num total de 90 resultados. Ambos os scripts aceitam o caminho para `summary_results.csv` como argumento; passe sempre o ficheiro da execução que pretende analisar.