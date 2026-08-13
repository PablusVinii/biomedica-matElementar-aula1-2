# BioMath Engine — Pipeline de Normalização de Sinais IoMT e Validação FHIR

[![Python Version](https://img.shields.io/badge/python-3.8%2B-blue.svg)](https://www.python.org/)
[![HL7 FHIR R4](https://img.shields.io/badge/HL7-FHIR%20R4-orange.svg)](https://hl7.org/fhir/R4/)
[![Medical Standards](https://img.shields.io/badge/Standards-LOINC%20%7C%20IEEE%2011073-green.svg)](https://loinc.org/)
[![License](https://img.shields.io/badge/license-MIT-brightgreen.svg)](LICENSE)

Este projeto de nível profissional demonstra a aplicação prática da **Matemática Elementar** na **Engenharia Biomédica** e **IoMT (Internet of Medical Things)**. Ele implementa um pipeline completo que coleta bytes brutos de um monitor multiparamétrico simulado, realiza validações de integridade numérica, executa quantização ADC, calibra sinais físicos, realiza integrações geométricas e cálculos logarítmicos e, por fim, serializa e valida os dados no padrão global de interoperabilidade médica **HL7 FHIR R4**.

---

## 🗺️ Arquitetura do Sistema e Fluxo de Dados

Abaixo está a jornada do dado biológico desde o hardware de aquisição até a camada de interoperabilidade de sistemas de saúde (EHR / PEP):

```text
+--------------------------------------------------------------------------------+
|                                JORNADA DO DADO                                 |
+--------------------------------------------------------------------------------+
                                                                                  
  [ Sensor Físico ]       --> Captura de sinais vitais (ex: ECG, Pressão, SpO2)
         │                                                                        
         ▼                                                                        
  [ Hardware IoMT ]       --> Transmite bytes em Hexadecimal pela serial/USB
         │                                                                        
         ▼                                                                        
┌───────────────────────┐                                                         
│  Parser de Borda      │ --> MÓDULO 1: Conversão Hex -> Dec e validação do 
│  (ParserSerial)       │               pacote utilizando Checksum Módulo 11
└──────────┬────────────┘                                                         
           │ (Payload Íntegro)                                                    
           ▼                                                                      
┌───────────────────────┐                                                         
│  Conversor ADC        │ --> MÓDULO 2: Quantização usando Frações e Razões 
│  (ADCConverter)       │               (V_lido = V_ref * (Digital / 2^n - 1))
└──────────┬────────────┘                                                         
           │ (Voltagem em mV)                                                     
           ▼                                                                      
┌───────────────────────┐                                                         
│  Calibrador           │ --> MÓDULO 3: Calibração usando Funções Lineares (y = ax + b)
│  (Calibrator)         │               Mapeamento de mV para mmHg, bpm, %
└──────────┬────────────┘                                                         
           │ (Sinais Fisiológicos Normalizados)                                   
           ▼                                                                      
┌───────────────────────┐                                                         
│  Análise Avançada     │ --> MÓDULO 4: PAM por Integração Geométrica (Trapézios)
│  (SignalAnalyzer)     │ --> MÓDULO 5: Escala Logarítmica (Ganho em dB e pH Gasometria)
└──────────┬────────────┘                                                         
           │ (Métricas e Médias Calculadas)                                       
           ▼                                                                      
┌───────────────────────┐                                                         
│  Serializador FHIR    │ --> MÓDULO 6: Criação de JSON Observation FHIR R4
│  (FHIRFormatter)      │               Mapeamento LOINC e IEEE 11073 (MDC)
└──────────┬────────────┘                                                         
           │                                                                      
           ▼                                                                      
  [ API PEP / EHR ]       --> Pronto para envio RESTful para prontuários de saúde
```

---

## 🧮 Correlação Matemática e Aplicação Biomédica

| Módulo do Pipeline | Conceito Matemático de Base | Aplicação Prática na Engenharia Biomédica |
| :--- | :--- | :--- |
| **1. Parser de Borda** | **Teoria dos Números & Aritmética Modular** | Recebe fluxo serial de bytes hexadecimais e valida a integridade física usando o algoritmo de **Módulo 11** para detectar corrupção eletromagnética em cabos médicos. |
| **2. Conversor ADC** | **Fração, Razões e Proporção** | Realiza a quantização digital em tensão de hardware. Converte leituras binárias discretas (0 a 1023) para voltagem equivalente (mV) com base no passo dinâmico do ADC. |
| **3. Calibração** | **Expressões Algébricas & Equações do 1º Grau** | Aplica a equação linear do transdutor ($y = ax + b$) calibrando a escala física de milivolts (mV) para grandezas de interesse (mmHg, bpm, %). |
| **4. Pressão Arterial Média** | **Perímetro e Área de Figuras Planas** | Calcula a **Pressão Arterial Média (PAM / MAP)** contínua aproximando a área sob a curva fisiológica cardíaca por **Regra Trapezoidal** (integração discreta geométrica). |
| **5. Biosinais & pH** | **Logaritmos e Escalas Logarítmicas** | Determina o ganho/atenuação de amplificadores de instrumentação médica em **Decibéis (dB)** e calcula o **pH Sanguíneo** de gasometria arterial a partir da concentração molar de íons $[H^+]$. |
| **6. Serializador FHIR** | **Estruturação de Dados e Codificação** | Agrupa as variáveis tratadas em um formato de dicionário JSON interoperável, ligando os resultados a terminologias globais (**LOINC** e **IEEE 11073 (MDC)**). |

---

## 🛠️ Detalhes Teóricos e Fórmulas

### Módulo 1: Checksum Módulo 11
Para evitar que dados corrompidos por ruído de linha causem diagnósticos errados, cada pacote transmite um dígito de validação.
Para uma sequência de bytes $B = [b_1, b_2, \dots, b_k]$, os pesos são aplicados da direita para a esquerda de $2$ a $11$.
$$\text{Soma} = \sum_{i=1}^{k} b_i \times w_i$$
$$\text{Checksum} = (11 - (\text{Soma} \bmod 11)) \bmod 11$$

### Módulo 2: Fração de Quantização do ADC
O conversor A/D do microcontrolador mapeia tensões para valores binários discretos. A tensão de entrada é obtida multiplicando a tensão de referência pela fração de escala:
$$V_{\text{lido}} = V_{\text{ref}} \times \left( \frac{\text{Valor\_Digital}}{2^n - 1} \right)$$
Onde $n$ é o número de bits de resolução (ex: $n=10 \implies 2^n - 1 = 1023$).

### Módulo 3: Equação Linear de Calibração
Os sensores transdutores geram saídas em tensão proporcionais à força exercida. A linearidade do transdutor é modelada como:
$$P_{\text{fisiológica}} = \text{Ganho} \times V_{\text{lido}} + \text{Offset}$$

### Módulo 4: Área Sob a Curva de Pressão (Regra Trapezoidal)
A Pressão Arterial Média é a integral do sinal de pressão dividido pelo período de tempo. Numericamente, dividimos a curva contínua em trapézios verticais de base $\Delta t$:
$$\text{PAM} = \frac{1}{T} \int_{0}^{T} P(t) \, dt \approx \frac{1}{N - 1} \sum_{i=1}^{N-1} \frac{P_i + P_{i+1}}{2}$$

### Módulo 5: Escalas Logarítmicas
- **Decibéis (Ganho de Tensão)**:
  $$\text{Ganho (dB)} = 20 \log_{10}\left(\frac{V_{\text{out}}}{V_{\text{in}}}\right)$$
- **Potencial de Hidrogênio (pH Sanguíneo)**:
  $$\text{pH} = -\log_{10}([H^+])$$

---

## 📁 Estrutura do Repositório

```text
├── biomath_engine.py      # Núcleo modular do pipeline Python (Orientado a Objetos)
├── main.py                # Script de simulação Python / fluxo executável completo
├── test_biomath_engine.py # Suíte de testes unitários Python (unittest)
├── index.html             # Interface Visual do Dashboard / Simulador Interativo
├── style.css              # Estilos premium em Vanilla CSS (Glassmorphism / Dark Mode)
├── app.js                 # Lógica client-side em JavaScript e gráficos interativos
└── README.md              # Documentação explicativa rica do projeto
```

---

## 🚀 Como Executar o Projeto

### 🐍 Backend e Simulação Local (Python)

#### Pré-requisitos
- **Python 3.8+** instalado.
- Não são necessárias dependências externas para rodar os scripts backend ou a suíte de testes.

#### Executando a Simulação IoMT
```bash
python main.py
```

#### Executando os Testes Automatizados
```bash
python -m unittest test_biomath_engine.py
```

### 🖥️ Frontend e Dashboard Visual (Web IDE)

A interface gráfica fornece um **Simulador Interativo** completo onde você pode testar em tempo real as fórmulas matemáticas da Engenharia Biomédica. É possível editar bytes brutos de transmissão, deslizar controles de resolução do ADC e ver as transformações refletidas instantaneamente em gráficos dinâmicos.

#### Testando Localmente
1. Dê um duplo-clique no arquivo `index.html` em seu computador ou abra-o em qualquer navegador moderno.
2. Toda a lógica executa de forma 100% offline e client-side.

#### Implantação no Vercel (Hospedagem Web Instantânea)
Por se tratar de uma aplicação web estática pura e de altíssimo desempenho, ela está pronta para publicação imediata e sem etapas de compilação:
1. Suba esta pasta para o seu repositório pessoal no **GitHub**.
2. Acesse o seu painel na [Vercel](https://vercel.com/) e adicione um **Novo Projeto**.
3. Vincule e importe o repositório clonado.
4. Clique em **Deploy** com as configurações padrões de fábrica. Em segundos, sua IDE Visual de IoMT estará online para compartilhamento em seu portfólio!


---

## 🔬 Exemplos de JSON HL7 FHIR Gerados

### Painel Composto de Pressão Arterial (Componentes: Sistólica, Diastólica e Média)
```json
{
  "resourceType": "Observation",
  "id": "obs-bp-1723554600000",
  "status": "final",
  "category": [
    {
      "coding": [
        {
          "system": "http://terminology.hl7.org/CodeSystem/observation-category",
          "code": "vital-signs",
          "display": "Vital Signs"
        }
      ]
    }
  ],
  "code": {
    "coding": [
      {
        "system": "http://loinc.org",
        "code": "85354-9",
        "display": "Blood pressure panel with all children optional"
      },
      {
        "system": "urn:iso:std:iso:11073:10101",
        "code": "150020",
        "display": "MDC_PRESS_BLD_NONINV"
      }
    ],
    "text": "Pressão Arterial Painel"
  },
  "subject": {
    "reference": "Patient/patient-iomt-45a"
  },
  "effectiveDateTime": "2026-08-13T13:10:48Z",
  "component": [
    {
      "code": {
        "coding": [
          {
            "system": "http://loinc.org",
            "code": "8480-6",
            "display": "Systolic blood pressure"
          },
          {
            "system": "urn:iso:std:iso:11073:10101",
            "code": "150021",
            "display": "MDC_PRESS_BLD_NONINV_SYS"
          }
        ]
      },
      "valueQuantity": {
        "value": 120.0,
        "unit": "mmHg",
        "system": "http://unitsofmeasure.org",
        "code": "mm[Hg]"
      }
    },
    {
      "code": {
        "coding": [
          {
            "system": "http://loinc.org",
            "code": "8462-4",
            "display": "Diastolic blood pressure"
          },
          {
            "system": "urn:iso:std:iso:11073:10101",
            "code": "150022",
            "display": "MDC_PRESS_BLD_NONINV_DIA"
          }
        ]
      },
      "valueQuantity": {
        "value": 80.0,
        "unit": "mmHg",
        "system": "http://unitsofmeasure.org",
        "code": "mm[Hg]"
      }
    },
    {
      "code": {
        "coding": [
          {
            "system": "http://loinc.org",
            "code": "8478-0",
            "display": "Mean blood pressure"
          },
          {
            "system": "urn:iso:std:iso:11073:10101",
            "code": "150023",
            "display": "MDC_PRESS_BLD_NONINV_MEAN"
          }
        ]
      },
      "valueQuantity": {
        "value": 93.33,
        "unit": "mmHg",
        "system": "http://unitsofmeasure.org",
        "code": "mm[Hg]"
      }
    }
  ]
}
```
