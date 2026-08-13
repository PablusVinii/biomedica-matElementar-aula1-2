"""
BioMath Engine — Suíte de Testes Unitários
-----------------------------------------
Este arquivo contém os testes automatizados para validar a exatidão matemática,
regras de tratamento de erro e serialização em conformidade com o padrão HL7 FHIR R4.

Autor: Engenheiro Biomédico Sênior & Arquiteto de Software de Saúde
"""

import unittest
from biomath_engine import (
    ParserSerial,
    ADCConverter,
    Calibrator,
    SignalAnalyzer,
    FHIRFormatter
)


class TestParserSerial(unittest.TestCase):
    """Testa a integridade física de rede/serial e cálculo do Módulo 11 (Módulo 1)."""

    def test_hex_to_decimal_conversion(self):
        self.assertEqual(ParserSerial.hex_to_decimal("02 1A 4B 03"), [2, 26, 75, 3])
        self.assertEqual(ParserSerial.hex_to_decimal("0x02 0x03"), [2, 3])
        self.assertEqual(ParserSerial.hex_to_decimal(""), [])
        with self.assertRaises(ValueError):
            ParserSerial.hex_to_decimal("ZZ YY XX")

    def test_calculate_checksum_modulo11(self):
        # Teste com valores específicos
        # Peso 2*4 + 3*3 + 4*2 = 8 + 9 + 8 = 25
        # 25 % 11 = 3
        # 11 - 3 = 8
        self.assertEqual(ParserSerial.calculate_checksum([2, 3, 4]), 8)

    def test_packet_building_and_validation(self):
        payload = [0x10, 0x02, 0x01, 0x02]
        packet = ParserSerial.build_packet(payload)
        
        # O cabeçalho é [0x02, 4] + payload -> [2, 4, 16, 2, 1, 2]
        # O checksum deve coincidir
        validated_payload = ParserSerial.parse_and_validate(packet)
        self.assertEqual(validated_payload, payload)

    def test_invalid_packets_scenarios(self):
        # Pacote muito curto
        with self.assertRaises(ValueError):
            ParserSerial.parse_and_validate([0x02, 0x01])

        # STX inválido
        with self.assertRaises(ValueError):
            ParserSerial.parse_and_validate([0x99, 0x01, 0xFF, 0x00, 0x03])

        # ETX inválido
        with self.assertRaises(ValueError):
            ParserSerial.parse_and_validate([0x02, 0x01, 0xFF, 0x00, 0x99])

        # Comprimento divergente
        with self.assertRaises(ValueError):
            ParserSerial.parse_and_validate([0x02, 0x05, 0xFF, 0x00, 0x03])

        # Checksum corrompido
        packet = ParserSerial.build_packet([0x10, 0x02, 0x01, 0x02])
        packet[-2] = (packet[-2] + 1) % 11  # Força falha de checksum
        with self.assertRaises(ValueError):
            ParserSerial.parse_and_validate(packet)


class TestADCConverter(unittest.TestCase):
    """Testa a quantização analógico-digital (Módulo 2)."""

    def test_adc_resolutions(self):
        # 10 bits: faixa 0 a 1023. Meio de escala em 3300mV de ref deve ser 1650mV
        v_lido = ADCConverter.convert_to_voltage(511, resolution_bits=10, v_ref_mv=3300.0)
        self.assertAlmostEqual(v_lido, 3300.0 * (511.0 / 1023.0), places=4)

        # Bounds
        self.assertEqual(ADCConverter.convert_to_voltage(0, resolution_bits=10), 0.0)
        self.assertEqual(ADCConverter.convert_to_voltage(1023, resolution_bits=10, v_ref_mv=3300.0), 3300.0)

    def test_adc_value_out_of_bounds(self):
        with self.assertRaises(ValueError):
            ADCConverter.convert_to_voltage(1024, resolution_bits=10)
        with self.assertRaises(ValueError):
            ADCConverter.convert_to_voltage(-1, resolution_bits=10)


class TestCalibrator(unittest.TestCase):
    """Testa as calibrações por equações lineares de primeiro grau (Módulo 3)."""

    def test_linear_device_equation(self):
        # y = 2x + 10
        self.assertEqual(Calibrator.calibrate(10, gain=2, offset=10), 30)

    def test_physiological_conversions(self):
        # Pressão Arterial: 3000mV -> 300mmHg
        self.assertAlmostEqual(Calibrator.convert_to_pressure(3000), 300.0)
        self.assertAlmostEqual(Calibrator.convert_to_pressure(1200), 120.0)

        # Frequência Cardíaca: 0mV -> 40bpm, 3000mV -> 220bpm
        self.assertAlmostEqual(Calibrator.convert_to_heart_rate(0), 40.0)
        self.assertAlmostEqual(Calibrator.convert_to_heart_rate(1500), 130.0)
        self.assertAlmostEqual(Calibrator.convert_to_heart_rate(3000), 220.0)

        # SpO2: 0mV -> 50%, 3000mV -> 100%
        self.assertAlmostEqual(Calibrator.convert_to_spo2(0), 50.0)
        self.assertAlmostEqual(Calibrator.convert_to_spo2(3000), 100.0)


class TestSignalAnalyzer(unittest.TestCase):
    """Testa algoritmos avançados: MAP geométrico (Módulo 4) e Logaritmos (Módulo 5)."""

    def test_trapezoidal_integration_for_map(self):
        # Se todos os valores forem iguais, a integral média (PAM) deve ser igual a esse valor
        pressures = [100.0, 100.0, 100.0, 100.0]
        self.assertAlmostEqual(SignalAnalyzer.calculate_map(pressures), 100.0)

        # Onda trapezoidal simples variando entre 80 e 120 mmHg
        # PAM = (1/(N-1)) * Sum((P[i] + P[i+1])/2)
        # Para [80, 120], PAM = (80 + 120) / 2 = 100
        self.assertAlmostEqual(SignalAnalyzer.calculate_map([80.0, 120.0]), 100.0)

    def test_map_errors(self):
        with self.assertRaises(ValueError):
            SignalAnalyzer.calculate_map([120.0])  # Precisa de 2 amostras no mínimo

    def test_decibel_gain(self):
        # Ganho de 10x na tensão corresponde a 20 dB
        self.assertAlmostEqual(SignalAnalyzer.calculate_db_gain(1.0, 10.0), 20.0)
        # Ganho de 100x na tensão corresponde a 40 dB
        self.assertAlmostEqual(SignalAnalyzer.calculate_db_gain(1.0, 100.0), 40.0)

    def test_ph_calculation(self):
        # [H+] = 10^-7 mol/L -> pH = 7.00
        self.assertAlmostEqual(SignalAnalyzer.calculate_ph(1e-7), 7.00)
        # Concentração fisiológica típica: 3.98e-8 mol/L -> pH ~7.40
        self.assertAlmostEqual(SignalAnalyzer.calculate_ph(3.98e-8), 7.40, places=2)

    def test_logarithmic_errors(self):
        with self.assertRaises(ValueError):
            SignalAnalyzer.calculate_db_gain(-1, 10)
        with self.assertRaises(ValueError):
            SignalAnalyzer.calculate_ph(-3.98e-8)


class TestFHIRFormatter(unittest.TestCase):
    """Testa a exportação de dados em saúde em formato JSON HL7 FHIR (Módulo 6)."""

    def test_single_observation_structure(self):
        obs = FHIRFormatter.create_observation(
            patient_id="pat-1",
            value=98.5,
            unit="%",
            ucum_code="%",
            loinc_code="2708-6",
            loinc_display="SpO2",
            mdc_code="150456",
            mdc_display="MDC_PULS_OXIM_SAT_O2"
        )
        
        self.assertEqual(obs["resourceType"], "Observation")
        self.assertEqual(obs["status"], "final")
        self.assertEqual(obs["subject"]["reference"], "Patient/pat-1")
        self.assertEqual(obs["valueQuantity"]["value"], 98.5)
        self.assertEqual(obs["valueQuantity"]["code"], "%")
        self.assertEqual(obs["valueQuantity"]["system"], "http://unitsofmeasure.org")
        
        # Valida códigos e codificações
        codings = obs["code"]["coding"]
        self.assertEqual(codings[0]["system"], "http://loinc.org")
        self.assertEqual(codings[0]["code"], "2708-6")
        self.assertEqual(codings[1]["system"], "urn:iso:std:iso:11073:10101")
        self.assertEqual(codings[1]["code"], "150456")

    def test_blood_pressure_composed_observation(self):
        obs = FHIRFormatter.create_blood_pressure_observation(
            patient_id="pat-1",
            systolic=120.0,
            diastolic=80.0,
            mean_arterial=93.33
        )
        
        self.assertEqual(obs["resourceType"], "Observation")
        self.assertEqual(obs["code"]["coding"][0]["code"], "85354-9")
        self.assertIn("component", obs)
        self.assertEqual(len(obs["component"]), 3)
        
        # Verifica componentes (Sistólica, Diastólica e Média)
        components = obs["component"]
        systolic_component = next(c for c in components if c["code"]["coding"][0]["code"] == "8480-6")
        diastolic_component = next(c for c in components if c["code"]["coding"][0]["code"] == "8462-4")
        mean_component = next(c for c in components if c["code"]["coding"][0]["code"] == "8478-0")
        
        self.assertEqual(systolic_component["valueQuantity"]["value"], 120.0)
        self.assertEqual(diastolic_component["valueQuantity"]["value"], 80.0)
        self.assertEqual(mean_component["valueQuantity"]["value"], 93.33)


if __name__ == "__main__":
    unittest.main()
