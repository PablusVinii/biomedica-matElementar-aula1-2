"""
BioMath Engine — Pipeline de Normalização de Sinais IoMT e Validação FHIR
-------------------------------------------------------------------------
Este módulo implementa a lógica central de processamento biomédico e
interoperabilidade para normalização de sinais de dispositivos IoMT.

Autor: Engenheiro Biomédico Sênior & Arquiteto de Software de Saúde
"""

import math
import logging
from datetime import datetime, timezone
from typing import Dict, List, Any, Optional

# Configuração básica de log para auditoria de borda
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("BioMathEngine")


class ParserSerial:
    """
    Classe responsável pelo Parser de Borda e Validação de Integridade (Módulo 1).
    Aplica conceitos de Teoria dos Números (Módulo 11) para validar a integridade
    de pacotes recebidos em hexadecimal de dispositivos IoMT.
    """

    STX = 0x02  # Start of Text
    ETX = 0x03  # End of Text

    @staticmethod
    def hex_to_decimal(hex_str: str) -> List[int]:
        """
        Converte uma string hexadecimal em uma lista de inteiros (decimais).
        Remove espaços em branco e formatações comuns.
        
        Args:
            hex_str (str): String hexadecimal (ex: "02 1A 4B 03" ou "021A4B03").
            
        Returns:
            List[int]: Lista de bytes convertidos em inteiros decimais.
        """
        clean_hex = hex_str.replace(" ", "").replace("0x", "").strip()
        if not clean_hex:
            return []
        
        try:
            return [int(clean_hex[i:i+2], 16) for i in range(0, len(clean_hex), 2)]
        except ValueError as e:
            raise ValueError(f"Formato hexadecimal inválido: {hex_str}. Detalhes: {e}")

    @staticmethod
    def calculate_checksum(data: List[int]) -> int:
        """
        Calcula o dígito verificador utilizando o algoritmo do Módulo 11.
        Aplica pesos decrescentes de 2 a 11 aos bytes da direita para a esquerda.
        
        Conceito Matemático: Aritmética Modular e Critérios de Divisibilidade.
        
        Args:
            data (List[int]): Lista de inteiros contendo o cabeçalho e payload.
            
        Returns:
            int: Dígito verificador calculado (0 a 10).
        """
        total = 0
        weight = 2
        
        # Processa os elementos da direita para a esquerda
        for val in reversed(data):
            total += val * weight
            weight += 1
            if weight > 11:
                weight = 2  # Reinicia o peso ao atingir o limite
                
        remainder = total % 11
        checksum = (11 - remainder) % 11
        return checksum

    @classmethod
    def build_packet(cls, payload: List[int]) -> List[int]:
        """
        Cria um pacote IoMT estruturado contendo STX, tamanho, payload, checksum e ETX.
        Útil para simulação de transmissões saudáveis de hardware.
        """
        length = len(payload)
        header_and_payload = [cls.STX, length] + payload
        checksum = cls.calculate_checksum(header_and_payload)
        return header_and_payload + [checksum, cls.ETX]

    @classmethod
    def parse_and_validate(cls, raw_bytes: List[int]) -> List[int]:
        """
        Realiza a análise do pacote de dados brutos e valida sua integridade.
        Caso o pacote esteja corrompido, realiza o descarte seguro e gera logs de auditoria.
        
        Estrutura Esperada do Pacote:
        [STX] [Length] [Payload (L bytes)] [Checksum] [ETX]
        
        Args:
            raw_bytes (List[int]): Lista de inteiros representando os bytes recebidos.
            
        Returns:
            List[int]: O payload decodificado se o pacote for íntegro.
            
        Raises:
            ValueError: Se o pacote for estruturalmente inválido ou corrompido.
        """
        if len(raw_bytes) < 5:
            err_msg = "Pacote descartado: tamanho insuficiente para estrutura mínima (STX + Len + Payload + Checksum + ETX)."
            logger.error(err_msg)
            raise ValueError(err_msg)

        stx = raw_bytes[0]
        length = raw_bytes[1]
        etx = raw_bytes[-1]
        received_checksum = raw_bytes[-2]
        payload = raw_bytes[2:-2]

        if stx != cls.STX:
            err_msg = f"Pacote descartado: Byte STX inválido (Esperado: 0x02, Recebido: 0x{stx:02X})."
            logger.error(err_msg)
            raise ValueError(err_msg)

        if etx != cls.ETX:
            err_msg = f"Pacote descartado: Byte ETX inválido (Esperado: 0x03, Recebido: 0x{etx:02X})."
            logger.error(err_msg)
            raise ValueError(err_msg)

        if len(payload) != length:
            err_msg = f"Pacote descartado: Tamanho do payload diverge do indicado (Esperado: {length}, Obtido: {len(payload)})."
            logger.error(err_msg)
            raise ValueError(err_msg)

        # O checksum é calculado sobre o cabeçalho (STX, Length) e o payload
        header_and_payload = [stx, length] + payload
        expected_checksum = cls.calculate_checksum(header_and_payload)

        if expected_checksum != received_checksum:
            err_msg = (
                f"CORRUPÇÃO DE DADOS DETECTADA! Módulo 11 falhou. "
                f"Checksum recebido: {received_checksum}, Checksum esperado: {expected_checksum}."
            )
            logger.error(err_msg)
            raise ValueError(err_msg)

        logger.info(f"Pacote validado com sucesso! Payload de {length} bytes extraído sem corrupção.")
        return payload


class ADCConverter:
    """
    Classe responsável pela Quantização e Resolução ADC (Módulo 2).
    Realiza a conversão de frações digitais lidas pelo conversor A/D para voltagem (mV).
    
    Conceito Matemático: Frações, Razões e Proporcionalidade.
    """

    @staticmethod
    def convert_to_voltage(
        digital_value: int,
        resolution_bits: int = 10,
        v_ref_mv: float = 3300.0
    ) -> float:
        """
        Aplica a fração de quantização para obter a tensão correspondente em milivolts.
        Fórmula: V_lido = V_ref * (Valor_Digital / (2^n - 1))
        
        Args:
            digital_value (int): Valor lido na porta digital do microcontrolador.
            resolution_bits (int): Resolução em bits do ADC (ex: 10 para 1023 escalas).
            v_ref_mv (float): Tensão de referência em milivolts (mV).
            
        Returns:
            float: Tensão calculada em milivolts (mV).
        """
        max_steps = (2 ** resolution_bits) - 1
        
        if not (0 <= digital_value <= max_steps):
            raise ValueError(
                f"Valor digital ({digital_value}) fora da faixa permitida "
                f"para a resolução de {resolution_bits} bits (0 a {max_steps})."
            )

        # Proporcionalidade direta
        fraction = digital_value / max_steps
        voltage = v_ref_mv * fraction
        
        logger.debug(
            f"Conversão ADC: {digital_value}/{max_steps} ({fraction:.4f}) "
            f"em V_ref de {v_ref_mv}mV -> {voltage:.2f}mV"
        )
        return voltage


class Calibrator:
    """
    Classe responsável pela Calibração e Equação do Dispositivo (Módulo 3).
    Aplica funções afins (equações de 1º grau) para mapear tensão em grandezas fisiológicas.
    
    Conceito Matemático: Expressões Algébricas e Função Linear (y = ax + b).
    """

    @staticmethod
    def calibrate(voltage_mv: float, gain: float, offset: float) -> float:
        """
        Aplica a equação da reta y = ax + b para calibrar a leitura analógica.
        
        Args:
            voltage_mv (float): Tensão de entrada (mV).
            gain (float): Coeficiente angular (a), que representa a sensibilidade/ganho.
            offset (float): Coeficiente linear (b), que representa o deslocamento zero.
            
        Returns:
            float: Valor calibrado na unidade fisiológica correta.
        """
        return (gain * voltage_mv) + offset

    @classmethod
    def convert_to_pressure(cls, voltage_mv: float) -> float:
        """
        Calibração para transdutor de pressão arterial invasiva/não-invasiva.
        Fórmula empírica: 0mV a 3000mV mapeia linearmente para 0 a 300 mmHg.
        a = 300 / 3000 = 0.1 mmHg/mV
        b = 0.0 mmHg
        """
        return cls.calibrate(voltage_mv, gain=0.1, offset=0.0)

    @classmethod
    def convert_to_heart_rate(cls, voltage_mv: float) -> float:
        """
        Calibração para frequência cardíaca (bpm).
        Fórmula empírica: 0mV a 3000mV mapeia linearmente para 40 a 220 bpm.
        a = (220 - 40) / 3000 = 180 / 3000 = 0.06 bpm/mV
        b = 40.0 bpm
        """
        return cls.calibrate(voltage_mv, gain=0.06, offset=40.0)

    @classmethod
    def convert_to_spo2(cls, voltage_mv: float) -> float:
        """
        Calibração para oximetria de pulso (% SpO2).
        Fórmula empírica: 0mV a 3000mV mapeia linearmente para 50 a 100%.
        a = (100 - 50) / 3000 = 50 / 3000 = 0.0166667 %/mV
        b = 50.0 %
        """
        return cls.calibrate(voltage_mv, gain=50.0 / 3000.0, offset=50.0)


class SignalAnalyzer:
    """
    Classe responsável pela análise avançada de sinais biológicos.
    Envolve cálculo de área (Integração Geométrica - Módulo 4) e Logaritmos (Módulo 5).
    """

    @staticmethod
    def calculate_map(pressures: List[float]) -> float:
        """
        Calcula a Pressão Arterial Média (PAM) a partir de uma curva de pressão.
        Aplica a Regra Trapezoidal para aproximar a área sob a curva fisiológica (AUC)
        e a divide pelo período de amostragem total.
        
        Conceito Matemático: Geometria Plana (Soma de Áreas de Trapézios) / Integração Numérica.
        Fórmula discreta: PAM = (1 / (N - 1)) * Sum_{i=1}^{N-1} ( (P_i + P_{i+1}) / 2 )
        
        Args:
            pressures (List[float]): Lista de amostras sequenciais da curva de pressão (mmHg).
            
        Returns:
            float: Pressão Arterial Média (mmHg).
        """
        n = len(pressures)
        if n < 2:
            raise ValueError("O sinal de pressão deve conter no mínimo 2 amostras para integração.")

        # Soma das áreas dos trapézios unitários dividida pelo comprimento
        # Como o intervalo dt é constante, ele cancela-se na média:
        # Área = dt * Sum((P[i] + P[i+1])/2)
        # Período = dt * (N - 1)
        # PAM = Área / Período = (1/(N-1)) * Sum((P[i] + P[i+1])/2)
        total_trapezoids_sum = sum((pressures[i] + pressures[i + 1]) / 2.0 for i in range(n - 1))
        mean_arterial_pressure = total_trapezoids_sum / (n - 1)
        
        logger.debug(
            f"Integração Geométrica: {n} amostras integradas -> PAM = {mean_arterial_pressure:.2f} mmHg"
        )
        return mean_arterial_pressure

    @staticmethod
    def calculate_db_gain(v_in: float, v_out: float) -> float:
        """
        Calcula a atenuação ou ganho de um amplificador biológico em Decibéis (dB).
        Fórmula: Ganho_dB = 20 * log10(V_out / V_in)
        
        Conceito Matemático: Propriedades de Logaritmos e Escalas Logarítmicas.
        
        Args:
            v_in (float): Tensão do sinal de entrada do eletrodo (mV).
            v_out (float): Tensão do sinal de saída após estágio de ganho (mV).
            
        Returns:
            float: Ganho do sinal em Decibéis (dB).
        """
        if v_in <= 0 or v_out <= 0:
            raise ValueError("Tensões de entrada e saída devem ser estritamente maiores que zero para cálculo logarítmico.")
            
        gain_db = 20.0 * math.log10(v_out / v_in)
        return gain_db

    @staticmethod
    def calculate_ph(hydrogen_ions_concentration: float) -> float:
        """
        Calcula o pH sanguíneo a partir da concentração de íons de hidrogênio [H+].
        Fórmula: pH = -log10([H+])
        
        Conceito Matemático: Função Logarítmica e Potencial de Hidrogênio.
        
        Args:
            hydrogen_ions_concentration (float): Concentração molar de H+ (mol/L).
            
        Returns:
            float: pH correspondente.
        """
        if hydrogen_ions_concentration <= 0:
            raise ValueError("A concentração de H+ deve ser estritamente positiva para cálculo de pH.")
            
        ph = -math.log10(hydrogen_ions_concentration)
        return ph


class FHIRFormatter:
    """
    Classe responsável pela serialização e geração de dados em formato HL7 FHIR R4 (Módulo 6).
    Mapeia os resultados fisiológicos processados com LOINC e IEEE 11073 (MDC).
    """

    SYSTEM_LOINC = "http://loinc.org"
    SYSTEM_IEEE = "urn:iso:std:iso:11073:10101"
    SYSTEM_UCUM = "http://unitsofmeasure.org"

    @classmethod
    def create_observation(
        cls,
        patient_id: str,
        value: float,
        unit: str,
        ucum_code: str,
        loinc_code: str,
        loinc_display: str,
        mdc_code: str,
        mdc_display: str,
        observation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gera um recurso individual Observation FHIR R4 para um único sinal fisiológico.
        
        Args:
            patient_id (str): Identificador do Paciente no PEP/EHR.
            value (float): Valor numérico medido e calibrado.
            unit (str): Exibição textual da unidade (ex: "bpm", "%").
            ucum_code (str): Código padrão UCUM para unidade (ex: "/min", "%").
            loinc_code (str): Código de conceito LOINC.
            loinc_display (str): Descrição do conceito LOINC.
            mdc_code (str): Código IEEE 11073.
            mdc_display (str): Descrição do código IEEE 11073.
            observation_id (str, opcional): ID exclusivo para o recurso.
            
        Returns:
            Dict[str, Any]: Estrutura dicionário JSON validada para FHIR R4.
        """
        now_str = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        obs_id = observation_id or f"obs-{int(datetime.now(timezone.utc).timestamp() * 1000)}"

        return {
            "resourceType": "Observation",
            "id": obs_id,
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
                        "system": cls.SYSTEM_LOINC,
                        "code": loinc_code,
                        "display": loinc_display
                    },
                    {
                        "system": cls.SYSTEM_IEEE,
                        "code": mdc_code,
                        "display": mdc_display
                    }
                ],
                "text": loinc_display
            },
            "subject": {
                "reference": f"Patient/{patient_id}"
            },
            "effectiveDateTime": now_str,
            "valueQuantity": {
                "value": round(value, 2),
                "unit": unit,
                "system": cls.SYSTEM_UCUM,
                "code": ucum_code
            }
        }

    @classmethod
    def create_blood_pressure_observation(
        cls,
        patient_id: str,
        systolic: float,
        diastolic: float,
        mean_arterial: float,
        observation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Gera um recurso Observation FHIR R4 composto (Blood Pressure Panel) contendo os
        componentes: Pressão Sistólica, Diastólica e Média.
        
        Args:
            patient_id (str): Identificador do Paciente no PEP.
            systolic (float): Valor sistólico calibrado (mmHg).
            diastolic (float): Valor diastólico calibrado (mmHg).
            mean_arterial (float): Valor médio (PAM) integrado geometricamente (mmHg).
            observation_id (str, opcional): ID exclusivo para o recurso.
            
        Returns:
            Dict[str, Any]: Recurso FHIR Observation estruturado como painel composto.
        """
        now_str = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        obs_id = observation_id or f"obs-bp-{int(datetime.now(timezone.utc).timestamp() * 1000)}"

        return {
            "resourceType": "Observation",
            "id": obs_id,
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
                        "system": cls.SYSTEM_LOINC,
                        "code": "85354-9",
                        "display": "Blood pressure panel with all children optional"
                    },
                    {
                        "system": cls.SYSTEM_IEEE,
                        "code": "150020",
                        "display": "MDC_PRESS_BLD_NONINV"
                    }
                ],
                "text": "Pressão Arterial Painel"
            },
            "subject": {
                "reference": f"Patient/{patient_id}"
            },
            "effectiveDateTime": now_str,
            "component": [
                {
                    "code": {
                        "coding": [
                            {
                                "system": cls.SYSTEM_LOINC,
                                "code": "8480-6",
                                "display": "Systolic blood pressure"
                            },
                            {
                                "system": cls.SYSTEM_IEEE,
                                "code": "150021",
                                "display": "MDC_PRESS_BLD_NONINV_SYS"
                            }
                        ]
                    },
                    "valueQuantity": {
                        "value": round(systolic, 2),
                        "unit": "mmHg",
                        "system": cls.SYSTEM_UCUM,
                        "code": "mm[Hg]"
                    }
                },
                {
                    "code": {
                        "coding": [
                            {
                                "system": cls.SYSTEM_LOINC,
                                "code": "8462-4",
                                "display": "Diastolic blood pressure"
                            },
                            {
                                "system": cls.SYSTEM_IEEE,
                                "code": "150022",
                                "display": "MDC_PRESS_BLD_NONINV_DIA"
                            }
                        ]
                    },
                    "valueQuantity": {
                        "value": round(diastolic, 2),
                        "unit": "mmHg",
                        "system": cls.SYSTEM_UCUM,
                        "code": "mm[Hg]"
                    }
                },
                {
                    "code": {
                        "coding": [
                            {
                                "system": cls.SYSTEM_LOINC,
                                "code": "8478-0",
                                "display": "Mean blood pressure"
                            },
                            {
                                "system": cls.SYSTEM_IEEE,
                                "code": "150023",
                                "display": "MDC_PRESS_BLD_NONINV_MEAN"
                            }
                        ]
                    },
                    "valueQuantity": {
                        "value": round(mean_arterial, 2),
                        "unit": "mmHg",
                        "system": cls.SYSTEM_UCUM,
                        "code": "mm[Hg]"
                    }
                }
            ]
        }
