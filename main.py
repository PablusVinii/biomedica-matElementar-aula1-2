"""
BioMath Engine — Script de Simulação e Demonstração do Pipeline IoMT
------------------------------------------------------------------
Este script simula a recepção de dados em formato hexadecimal por uma porta serial,
passando pelas etapas de integridade (Módulo 1), quantização (Módulo 2),
calibração (Módulo 3), análise matemática avançada (Módulos 4 e 5) e FHIR (Módulo 6).

Autor: Engenheiro Biomédico Sênior & Arquiteto de Software de Saúde
"""

import json
from biomath_engine import (
    ParserSerial,
    ADCConverter,
    Calibrator,
    SignalAnalyzer,
    FHIRFormatter
)

def run_simulation():
    print("=" * 80)
    print("      BIOMATH ENGINE — PIPELINE DE NORMALIZAÇÃO IOMT & VALIDAÇÃO FHIR")
    print("=" * 80)
    print("\n[+] Iniciando simulação de recepção de dados fisiológicos...\n")

    # Paciente de Simulação
    patient_id = "patient-iomt-45a"

    # =========================================================================
    # SIMULAÇÃO 1: Curva de Pressão Arterial Contínua (Cálculo de PAS, PAD e PAM)
    # =========================================================================
    print("-" * 80)
    print("SIMULAÇÃO 1: Sinal contínuo de Pressão Arterial (Onda Fisiológica)")
    print("-" * 80)
    
    # Payload para Pressão Arterial:
    # Byte 0: ID da métrica (0x10 = Pressão Arterial)
    # Byte 1: Número de amostras (10 amostras)
    # Bytes seguintes: 10 amostras de 16 bits (MSB, LSB) representando leituras do ADC de 10 bits.
    # Valores ADC simulados:
    # 248, 270, 310, 350, 372, 355, 330, 290, 260, 248 (representando faixa de ~80mmHg a ~120mmHg)
    raw_payload_bp = [
        0x10,  # ID Pressão
        0x0A,  # N = 10 amostras
        0x00, 0xF8,  # 248
        0x01, 0x0E,  # 270
        0x01, 0x36,  # 310
        0x01, 0x5E,  # 350
        0x01, 0x74,  # 372
        0x01, 0x63,  # 355
        0x01, 0x4A,  # 330
        0x01, 0x22,  # 290
        0x01, 0x04,  # 260
        0x00, 0xF8   # 248
    ]
    
    # Construção do pacote serial simulado com Módulo 11
    packet_bp = ParserSerial.build_packet(raw_payload_bp)
    hex_packet_bp = " ".join(f"{b:02X}" for b in packet_bp)
    
    print(f"[Passo 1.1] Bytes brutos recebidos da serial (Hexadecimal):")
    print(f"  --> {hex_packet_bp}")
    
    # Módulo 1: Parser de Borda e Validação
    parsed_payload_bp = ParserSerial.parse_and_validate(packet_bp)
    print(f"[Passo 1.2] Módulo 1 - Validação Módulo 11 OK! Payload íntegro extraído.")

    # Reconstrói os dados de 16 bits a partir do payload
    num_samples = parsed_payload_bp[1]
    adc_samples = []
    for i in range(num_samples):
        msb = parsed_payload_bp[2 + 2*i]
        lsb = parsed_payload_bp[2 + 2*i + 1]
        adc_samples.append((msb << 8) | lsb)
        
    print(f"[Passo 1.3] Amostras digitais lidas pelo ADC (10-bit): {adc_samples}")

    # Módulo 2: Quantização (ADC -> mV)
    voltages_mv = [ADCConverter.convert_to_voltage(val, resolution_bits=10, v_ref_mv=3300.0) for val in adc_samples]
    print(f"[Passo 1.4] Módulo 2 - Voltagem calculada (mV): {[round(v, 2) for v in voltages_mv]}")

    # Módulo 3: Calibração (mV -> mmHg)
    pressures_mmhg = [Calibrator.convert_to_pressure(v) for v in voltages_mv]
    print(f"[Passo 1.5] Módulo 3 - Curva calibrada (mmHg): {[round(p, 2) for p in pressures_mmhg]}")

    # Módulo 4: Cálculo da PAM por Integração Geométrica (Trapézios)
    systolic_bp = max(pressures_mmhg)
    diastolic_bp = min(pressures_mmhg)
    mean_arterial_pressure = SignalAnalyzer.calculate_map(pressures_mmhg)
    
    print(f"[Passo 1.6] Módulo 4 - Cálculo da Pressão Arterial Média por área sob a curva:")
    print(f"  - Pressão Sistólica (PAS): {systolic_bp:.2f} mmHg")
    print(f"  - Pressão Diastólica (PAD): {diastolic_bp:.2f} mmHg")
    print(f"  - Pressão Arterial Média (PAM): {mean_arterial_pressure:.2f} mmHg (Método dos Trapézios)")

    # Módulo 6: Serialização FHIR
    fhir_bp = FHIRFormatter.create_blood_pressure_observation(
        patient_id=patient_id,
        systolic=systolic_bp,
        diastolic=diastolic_bp,
        mean_arterial=mean_arterial_pressure
    )
    print(f"[Passo 1.7] Módulo 6 - Recurso FHIR Observation (Blood Pressure Panel) gerado:")
    print(json.dumps(fhir_bp, indent=2, ensure_ascii=False))


    # =========================================================================
    # SIMULAÇÃO 2: Frequência Cardíaca e Oximetria de Pulso (SpO2)
    # =========================================================================
    print("\n" + "-" * 80)
    print("SIMULAÇÃO 2: Sinais Fisiológicos (Frequência Cardíaca e Oximetria)")
    print("-" * 80)

    # Payload para Frequência Cardíaca (ID: 0x20, N: 1 amostra, Valor: 165 -> 72bpm)
    raw_payload_hr = [0x20, 0x01, 0x00, 0xA5]
    packet_hr = ParserSerial.build_packet(raw_payload_hr)
    parsed_payload_hr = ParserSerial.parse_and_validate(packet_hr)
    adc_hr = (parsed_payload_hr[2] << 8) | parsed_payload_hr[3]
    v_hr = ADCConverter.convert_to_voltage(adc_hr)
    hr_val = Calibrator.convert_to_heart_rate(v_hr)
    
    fhir_hr = FHIRFormatter.create_observation(
        patient_id=patient_id,
        value=hr_val,
        unit="bpm",
        ucum_code="/min",
        loinc_code="8867-4",
        loinc_display="Heart rate",
        mdc_code="147842",
        mdc_display="MDC_ECG_HEART_RATE"
    )
    print(f"[+] Frequência Cardíaca calculada: {hr_val:.2f} bpm")
    print(f"Recurso FHIR (Heart Rate):")
    print(json.dumps(fhir_hr, indent=2, ensure_ascii=False))

    # Payload para SpO2 (ID: 0x30, N: 1 amostra, Valor: 893 -> 98%)
    raw_payload_spo2 = [0x30, 0x01, 0x03, 0x7D]
    packet_spo2 = ParserSerial.build_packet(raw_payload_spo2)
    parsed_payload_spo2 = ParserSerial.parse_and_validate(packet_spo2)
    adc_spo2 = (parsed_payload_spo2[2] << 8) | parsed_payload_spo2[3]
    v_spo2 = ADCConverter.convert_to_voltage(adc_spo2)
    spo2_val = Calibrator.convert_to_spo2(v_spo2)

    fhir_spo2 = FHIRFormatter.create_observation(
        patient_id=patient_id,
        value=spo2_val,
        unit="%",
        ucum_code="%",
        loinc_code="2708-6",
        loinc_display="Oxygen saturation in Arterial blood by Pulse oximetry",
        mdc_code="150456",
        mdc_display="MDC_PULS_OXIM_SAT_O2"
    )
    print(f"\n[+] Saturação de Oxigênio (SpO2) calculada: {spo2_val:.2f} %")
    print(f"Recurso FHIR (SpO2):")
    print(json.dumps(fhir_spo2, indent=2, ensure_ascii=False))


    # =========================================================================
    # SIMULAÇÃO 3: Ganho de Amplificador e pH Sanguíneo (Análise Logarítmica)
    # =========================================================================
    print("\n" + "-" * 80)
    print("SIMULAÇÃO 3: Módulo 5 - Análise Logarítmica (Ganho em dB e pH Sanguíneo)")
    print("-" * 80)

    # 1. Ganho do Biosinal (ex: amplificador de sinal de ECG)
    # Sinal de entrada de 1.5 mV, saída amplificada de 150.0 mV
    v_in = 1.5
    v_out = 150.0
    db_gain = SignalAnalyzer.calculate_db_gain(v_in, v_out)
    print(f"[+] Ganho de Biosinal calculado (Módulo 5):")
    print(f"  - Tensão de entrada (V_in): {v_in} mV")
    print(f"  - Tensão de saída (V_out): {v_out} mV")
    print(f"  - Ganho do Amplificador: {db_gain:.2f} dB (Fórmula: 20 * log10(V_out/V_in))")

    # 2. pH Sanguíneo (Concentração de H+ de 3.98 x 10^-8 mol/L -> pH ~7.40)
    h_conc = 3.98e-8
    ph_value = SignalAnalyzer.calculate_ph(h_conc)
    print(f"\n[+] Cálculo de pH Sanguíneo para Gasometria:")
    print(f"  - Concentração molar de íons H+: {h_conc} mol/L")
    print(f"  - pH Sanguíneo normalizado: {ph_value:.2f} (Fórmula: -log10([H+]))")

    fhir_ph = FHIRFormatter.create_observation(
        patient_id=patient_id,
        value=ph_value,
        unit="pH",
        ucum_code="[pH]",
        loinc_code="11558-4",
        loinc_display="pH of Blood",
        mdc_code="160012",
        mdc_display="MDC_CONC_PH_BLOOD"
    )
    print(f"Recurso FHIR (pH Sanguíneo):")
    print(json.dumps(fhir_ph, indent=2, ensure_ascii=False))


    # =========================================================================
    # SIMULAÇÃO 4: Teste de Resiliência - Descarte Seguro de Pacote Corrompido
    # =========================================================================
    print("\n" + "-" * 80)
    print("SIMULAÇÃO 4: Resiliência de Borda - Detecção de Corrupção de Dados")
    print("-" * 80)

    # Cria pacote de SpO2 íntegro
    corrupted_packet = ParserSerial.build_packet([0x30, 0x01, 0x03, 0x7D])
    # Introduce an error by changing the checksum byte manually
    # The checksum is the second to last byte in the packet
    original_checksum = corrupted_packet[-2]
    corrupted_packet[-2] = (original_checksum + 1) % 11  # Altera checksum para forçar falha
    
    print(f"[!] Pacote corrompido propositalmente (Checksum inválido):")
    print(f"  --> {' '.join(f'{b:02X}' for b in corrupted_packet)}")
    
    try:
        ParserSerial.parse_and_validate(corrupted_packet)
    except ValueError as e:
        print(f"\n[x] SUCESSO NO TRATAMENTO DE ERRO: O pipeline identificou e descartou o pacote com segurança.")
        print(f"    Detalhes do erro interceptado: {e}")

    print("\n" + "=" * 80)
    print("                FIM DA SIMULAÇÃO COM SUCESSO!")
    print("=" * 80)

if __name__ == "__main__":
    run_simulation()
