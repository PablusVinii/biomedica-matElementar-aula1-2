/**
 * BioMath Engine — Client-Side Core Pipeline & IDE Controller
 * ES6 Vanilla JavaScript implementation of the biomedical signal pipeline.
 */

document.addEventListener("DOMContentLoaded", () => {
    
    // --- State Variables ---
    let chartInstance = null;
    let currentMetricId = 0x10; // 0x10 = Blood Pressure, 0x20 = HR, 0x30 = SpO2

    // --- DOM Elements ---
    const hexInput = document.getElementById("hex-input");
    const checksumBox = document.getElementById("checksum-status-box");
    const checksumTitle = document.getElementById("checksum-status-title");
    const checksumDesc = document.getElementById("checksum-status-desc");
    const alertIconContainer = document.getElementById("alert-icon-container");

    const sliderAdcBits = document.getElementById("slider-adc-bits");
    const sliderVref = document.getElementById("slider-vref");
    const sliderGain = document.getElementById("slider-gain");
    const sliderOffset = document.getElementById("slider-offset");

    const valAdcBits = document.getElementById("val-adc-bits");
    const valVref = document.getElementById("val-vref");
    const valGain = document.getElementById("val-gain");
    const valOffset = document.getElementById("val-offset");

    const statMax = document.getElementById("stat-max");
    const statMin = document.getElementById("stat-min");
    const statMean = document.getElementById("stat-mean");
    const unitMax = document.getElementById("unit-max");
    const unitMin = document.getElementById("unit-min");
    const unitMean = document.getElementById("unit-mean");

    const gainVin = document.getElementById("gain-vin");
    const gainVout = document.getElementById("gain-vout");
    const resGainDb = document.getElementById("res-gain-db");

    const phHconc = document.getElementById("ph-hconc");
    const resPhVal = document.getElementById("res-ph-val");

    const fhirJsonOutput = document.getElementById("fhir-json-output");
    const btnCopyJson = document.getElementById("btn-copy-json");
    const fhirBadgeText = document.getElementById("fhir-badge-text");
    const fhirBadgeDot = document.getElementById("fhir-badge-dot");

    // Presets Buttons
    const presetBP = document.getElementById("preset-bp");
    const presetHR = document.getElementById("preset-hr");
    const presetSpO2 = document.getElementById("preset-spo2");
    const presetCorrupted = document.getElementById("preset-corrupted");

    // --- SVGs for Checksum Alerts ---
    const svgWait = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#9aa0a6" stroke-width="2"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>`;
    const svgValid = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#05ffa1" stroke-width="2.5"><polyline points="20 6 9 17 4 12"/></svg>`;
    const svgError = `<svg viewBox="0 0 24 24" width="24" height="24" fill="none" stroke="#ff073a" stroke-width="2.5"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;

    // Set initial alert icon
    alertIconContainer.innerHTML = svgWait;

    // =========================================================================
    // MÓDULO 1: Parser e Checksum Módulo 11 (Teoria dos Números)
    // =========================================================================

    /**
     * Calcula o checksum do Módulo 11 com pesos de 2 a 11 (direita para esquerda).
     */
    function calculateModulo11(data) {
        let total = 0;
        let weight = 2;
        for (let i = data.length - 1; i >= 0; i--) {
            total += data[i] * weight;
            weight++;
            if (weight > 11) {
                weight = 2;
            }
        }
        let remainder = total % 11;
        return (11 - remainder) % 11;
    }

    /**
     * Constrói uma string hexadecimal espaçada a partir de um payload e calcula checksum válido.
     */
    function buildHexPacket(metricId, payload) {
        const stx = 0x02;
        const length = payload.length;
        const headerAndPayload = [stx, length, metricId].concat(payload);
        const checksum = calculateModulo11(headerAndPayload);
        const etx = 0x03;
        
        const fullPacket = headerAndPayload.concat([checksum, etx]);
        return fullPacket.map(b => b.toString(16).padStart(2, '0').toUpperCase()).join(" ");
    }

    /**
     * Converte uma string hex em lista de bytes
     */
    function hexToBytes(hexStr) {
        const cleanHex = hexStr.replace(/\s+/g, "").replace(/0x/gi, "");
        if (!cleanHex) return [];
        const bytes = [];
        for (let i = 0; i < cleanHex.length; i += 2) {
            bytes.push(parseInt(cleanHex.substring(i, i + 2), 16));
        }
        return bytes;
    }

    /**
     * Valida o pacote e extrai o payload
     */
    function parseAndValidate(bytes) {
        if (bytes.length < 6) {
            throw new Error("Tamanho insuficiente para estrutura mínima (STX + Len + MetricID + Payload + Checksum + ETX).");
        }

        const stx = bytes[0];
        const length = bytes[1];
        const metricId = bytes[2];
        const etx = bytes[bytes.length - 1];
        const receivedChecksum = bytes[bytes.length - 2];
        
        // Payload está entre o ID da métrica e o Checksum
        const payload = bytes.slice(3, bytes.length - 2);

        if (stx !== 0x02) {
            throw new Error(`Byte STX inválido (Esperado: 0x02, Recebido: 0x${stx.toString(16).toUpperCase().padStart(2, '0')}).`);
        }

        if (etx !== 0x03) {
            throw new Error(`Byte ETX inválido (Esperado: 0x03, Recebido: 0x${etx.toString(16).toUpperCase().padStart(2, '0')}).`);
        }

        if (payload.length !== length) {
            throw new Error(`Tamanho do payload diverge do indicado (Esperado: ${length}, Obtido: ${payload.length}).`);
        }

        // Checksum calculado sobre cabeçalho + payload (exclui o checksum e o ETX)
        const headerAndPayload = bytes.slice(0, bytes.length - 2);
        const expectedChecksum = calculateModulo11(headerAndPayload);

        if (expectedChecksum !== receivedChecksum) {
            throw new Error(`Falha no Módulo 11! Checksum recebido: ${receivedChecksum}, Checksum esperado: ${expectedChecksum}.`);
        }

        currentMetricId = metricId;
        return { metricId, payload };
    }

    // =========================================================================
    // MÓDULO 2 & 3: ADC e Calibração Linear
    // =========================================================================

    /**
     * Converte valor digital em tensão (mV)
     */
    function adcToVoltage(digitalVal, bits, vRef) {
        const maxSteps = Math.pow(2, bits) - 1;
        if (digitalVal < 0 || digitalVal > maxSteps) {
            throw new Error(`Valor digital fora dos limites para ${bits} bits (0 a ${maxSteps}).`);
        }
        return vRef * (digitalVal / maxSteps);
    }

    /**
     * Aplica calibração linear y = ax + b
     */
    function calibrate(voltage, gain, offset) {
        return (gain * voltage) + offset;
    }

    // =========================================================================
    // MÓDULO 4: PAM por Integração Numérica dos Trapézios
    // =========================================================================

    /**
     * Calcula o valor médio usando a regra trapezoidal discreta
     */
    function calculateMeanTrapezoidal(values) {
        if (values.length < 2) return values[0] || 0;
        let sum = 0;
        for (let i = 0; i < values.length - 1; i++) {
            sum += (values[i] + values[i + 1]) / 2.0;
        }
        return sum / (values.length - 1);
    }

    // =========================================================================
    // MÓDULO 5: Cálculos Logarítmicos
    // =========================================================================

    function calculateDbGain(vin, vout) {
        if (vin <= 0 || vout <= 0) return 0;
        return 20 * Math.log10(vout / vin);
    }

    function calculatePh(hconc) {
        if (hconc <= 0) return 0;
        return -Math.log10(hconc);
    }

    // =========================================================================
    // MÓDULO 6: Serialização HL7 FHIR R4
    // =========================================================================

    function buildFHIRBloodPressure(systolic, diastolic, mean) {
        const nowStr = new Date().toISOString();
        return {
            resourceType: "Observation",
            id: `obs-bp-${Date.now()}`,
            status: "final",
            category: [
                {
                    coding: [
                        {
                            system: "http://terminology.hl7.org/CodeSystem/observation-category",
                            code: "vital-signs",
                            display: "Vital Signs"
                        }
                    ]
                }
            ],
            code: {
                coding: [
                    {
                        system: "http://loinc.org",
                        code: "85354-9",
                        display: "Blood pressure panel with all children optional"
                    },
                    {
                        system: "urn:iso:std:iso:11073:10101",
                        code: "150020",
                        display: "MDC_PRESS_BLD_NONINV"
                    }
                ],
                text: "Pressão Arterial Painel"
            },
            subject: {
                reference: "Patient/patient-iomt-45a"
            },
            effectiveDateTime: nowStr,
            component: [
                {
                    code: {
                        coding: [
                            {
                                system: "http://loinc.org",
                                code: "8480-6",
                                display: "Systolic blood pressure"
                            },
                            {
                                system: "urn:iso:std:iso:11073:10101",
                                code: "150021",
                                display: "MDC_PRESS_BLD_NONINV_SYS"
                            }
                        ]
                    },
                    valueQuantity: {
                        value: Number(systolic.toFixed(2)),
                        unit: "mmHg",
                        system: "http://unitsofmeasure.org",
                        code: "mm[Hg]"
                    }
                },
                {
                    code: {
                        coding: [
                            {
                                system: "http://loinc.org",
                                code: "8462-4",
                                display: "Diastolic blood pressure"
                            },
                            {
                                system: "urn:iso:std:iso:11073:10101",
                                code: "150022",
                                display: "MDC_PRESS_BLD_NONINV_DIA"
                            }
                        ]
                    },
                    valueQuantity: {
                        value: Number(diastolic.toFixed(2)),
                        unit: "mmHg",
                        system: "http://unitsofmeasure.org",
                        code: "mm[Hg]"
                    }
                },
                {
                    code: {
                        coding: [
                            {
                                system: "http://loinc.org",
                                code: "8478-0",
                                display: "Mean blood pressure"
                            },
                            {
                                system: "urn:iso:std:iso:11073:10101",
                                code: "150023",
                                display: "MDC_PRESS_BLD_NONINV_MEAN"
                            }
                        ]
                    },
                    valueQuantity: {
                        value: Number(mean.toFixed(2)),
                        unit: "mmHg",
                        system: "http://unitsofmeasure.org",
                        code: "mm[Hg]"
                    }
                }
            ]
        };
    }

    function buildFHIRObservation(value, unit, ucum, loinc, loincDisp, mdc, mdcDisp) {
        const nowStr = new Date().toISOString();
        return {
            resourceType: "Observation",
            id: `obs-${Date.now()}`,
            status: "final",
            category: [
                {
                    coding: [
                        {
                            system: "http://terminology.hl7.org/CodeSystem/observation-category",
                            code: "vital-signs",
                            display: "Vital Signs"
                        }
                    ]
                }
            ],
            code: {
                coding: [
                    {
                        system: "http://loinc.org",
                        code: loinc,
                        display: loincDisp
                    },
                    {
                        system: "urn:iso:std:iso:11073:10101",
                        code: mdc,
                        display: mdcDisp
                    }
                ],
                text: loincDisp
            },
            subject: {
                reference: "Patient/patient-iomt-45a"
            },
            effectiveDateTime: nowStr,
            valueQuantity: {
                value: Number(value.toFixed(2)),
                unit: unit,
                system: "http://unitsofmeasure.org",
                code: ucum
            }
        };
    }

    // =========================================================================
    // VISUALS & TELEMETRY CHART
    // =========================================================================

    function updateChart(dataPoints, labelUnit) {
        const ctx = document.getElementById("telemetry-chart").getContext("2d");
        
        // Crie gradiente para preenchimento de trapézios (área integrada)
        const gradient = ctx.createLinearGradient(0, 0, 0, 250);
        gradient.addColorStop(0, "rgba(0, 242, 254, 0.25)");
        gradient.addColorStop(1, "rgba(112, 0, 255, 0.02)");

        const labels = dataPoints.map((_, index) => `t${index}`);

        if (chartInstance) {
            chartInstance.destroy();
        }

        chartInstance = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: `Leituras Calibradas (${labelUnit})`,
                    data: dataPoints,
                    borderColor: '#00f2fe',
                    borderWidth: 3,
                    pointBackgroundColor: '#0b0c10',
                    pointBorderColor: '#00f2fe',
                    pointBorderWidth: 2,
                    pointRadius: 5,
                    pointHoverRadius: 7,
                    fill: true,
                    backgroundColor: gradient,
                    tension: 0.35
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    }
                },
                scales: {
                    x: {
                        grid: {
                            color: 'rgba(255, 255, 255, 0.04)'
                        },
                        ticks: {
                            color: '#9aa0a6',
                            font: { family: 'Plus Jakarta Sans', size: 10 }
                        }
                    },
                    y: {
                        grid: {
                            color: 'rgba(255, 255, 255, 0.04)'
                        },
                        ticks: {
                            color: '#9aa0a6',
                            font: { family: 'Plus Jakarta Sans', size: 10 }
                        }
                    }
                }
            }
        });
    }

    // =========================================================================
    // PIPELINE EXECUTION ENGINE
    // =========================================================================

    function runPipeline() {
        const hex = hexInput.value;
        const bytes = hexToBytes(hex);
        
        // Reset classes
        checksumBox.className = "checksum-alert";
        alertIconContainer.innerHTML = svgWait;
        fhirBadgeText.textContent = "Aguardando";
        fhirBadgeText.className = "color-blue";
        fhirBadgeDot.className = "status-dot bg-blue";

        if (bytes.length === 0) {
            checksumTitle.textContent = "Sem dados";
            checksumDesc.textContent = "Por favor selecione ou digite uma cadeia de bytes.";
            fhirJsonOutput.textContent = "{}";
            return;
        }

        try {
            // Módulo 1: Parser & Checksum Modulo 11
            const { metricId, payload } = parseAndValidate(bytes);
            
            checksumBox.classList.add("valid");
            alertIconContainer.innerHTML = svgValid;
            checksumTitle.textContent = "Checksum Válido!";
            checksumDesc.textContent = `Módulo 11 aprovado. Total de bytes lidos: ${bytes.length}.`;

            // Módulo 2: Decodificação + Quantização do ADC
            const adcBits = parseInt(sliderAdcBits.value);
            const vRef = parseFloat(sliderVref.value);
            const gain = parseFloat(sliderGain.value);
            const offset = parseFloat(sliderOffset.value);

            // Reconstrução de amostras de 16 bits baseadas no layout
            const adcValues = [];
            
            if (metricId === 0x10) { // Blood Pressure
                const numSamples = payload[0];
                for (let i = 0; i < numSamples; i++) {
                    const msb = payload[1 + 2*i];
                    const lsb = payload[1 + 2*i + 1];
                    if (msb !== undefined && lsb !== undefined) {
                        adcValues.push((msb << 8) | lsb);
                    }
                }
            } else if (metricId === 0x20 || metricId === 0x30) { // HR / SpO2
                const numSamples = payload[0];
                for (let i = 0; i < numSamples; i++) {
                    const msb = payload[1 + 2*i];
                    const lsb = payload[1 + 2*i + 1];
                    if (msb !== undefined && lsb !== undefined) {
                        adcValues.push((msb << 8) | lsb);
                    }
                }
            } else {
                throw new Error(`ID de métrica desconhecido: 0x${metricId.toString(16).toUpperCase()}`);
            }

            // Quantização e Calibração (Módulo 2 e 3)
            const physicalValues = adcValues.map(val => {
                const voltage = adcToVoltage(val, adcBits, vRef);
                return calibrate(voltage, gain, offset);
            });

            // Metas de exibição
            let maxVal = 0;
            let minVal = 0;
            let meanVal = 0;
            let unitStr = "mmHg";
            let fhirJSON = {};

            if (metricId === 0x10) {
                // Módulo 4: PAM por Trapézios
                maxVal = Math.max(...physicalValues);
                minVal = Math.min(...physicalValues);
                meanVal = calculateMeanTrapezoidal(physicalValues);
                unitStr = "mmHg";
                
                // Módulo 6: FHIR Observation
                fhirJSON = buildFHIRBloodPressure(maxVal, minVal, meanVal);

                // Configura estatísticas do painel
                statMax.textContent = maxVal.toFixed(2);
                statMin.textContent = minVal.toFixed(2);
                statMean.textContent = meanVal.toFixed(2);
                
                unitMax.textContent = unitStr;
                unitMin.textContent = unitStr;
                unitMean.textContent = unitStr;

                updateChart(physicalValues, unitStr);

            } else if (metricId === 0x20) { // Frequência Cardíaca
                meanVal = physicalValues[0] || 0;
                maxVal = meanVal;
                minVal = meanVal;
                unitStr = "bpm";

                fhirJSON = buildFHIRObservation(
                    meanVal, "bpm", "/min", "8867-4", 
                    "Heart rate", "147842", "MDC_ECG_HEART_RATE"
                );

                statMax.textContent = "-";
                statMin.textContent = "-";
                statMean.textContent = meanVal.toFixed(2);
                
                unitMax.textContent = "";
                unitMin.textContent = "";
                unitMean.textContent = unitStr;

                updateChart([meanVal], unitStr);

            } else if (metricId === 0x30) { // SpO2
                meanVal = physicalValues[0] || 0;
                maxVal = meanVal;
                minVal = meanVal;
                unitStr = "%";

                fhirJSON = buildFHIRObservation(
                    meanVal, "%", "%", "2708-6", 
                    "Oxygen saturation in Arterial blood by Pulse oximetry", 
                    "150456", "MDC_PULS_OXIM_SAT_O2"
                );

                statMax.textContent = "-";
                statMin.textContent = "-";
                statMean.textContent = meanVal.toFixed(2);
                
                unitMax.textContent = "";
                unitMin.textContent = "";
                unitMean.textContent = unitStr;

                updateChart([meanVal], unitStr);
            }

            // Exibir JSON formatado
            fhirJsonOutput.textContent = JSON.stringify(fhirJSON, null, 2);
            
            // Ativa selo FHIR
            fhirBadgeText.textContent = "Compatível";
            fhirBadgeText.className = "color-green";
            fhirBadgeDot.className = "status-dot pulse-green";

        } catch (err) {
            checksumBox.classList.add("error");
            alertIconContainer.innerHTML = svgError;
            checksumTitle.textContent = "Erro de Processamento";
            checksumDesc.textContent = err.message;
            fhirJsonOutput.textContent = "{}";
        }
    }

    // =========================================================================
    // DYNAMIC INTERACTION: SLIDERS & INPUTS
    // =========================================================================

    function updateSliderLabels() {
        valAdcBits.textContent = sliderAdcBits.value;
        valVref.textContent = `${sliderVref.value} mV`;
        valGain.textContent = parseFloat(sliderGain.value).toFixed(4);
        valOffset.textContent = parseFloat(sliderOffset.value).toFixed(1);
    }

    // Sliders input events
    [sliderAdcBits, sliderVref, sliderGain, sliderOffset].forEach(slider => {
        slider.addEventListener("input", () => {
            updateSliderLabels();
            runPipeline();
        });
    });

    // Hex Textarea manual updates
    hexInput.addEventListener("input", runPipeline);

    // Módulo 5 Logarithmic sliders/inputs
    function runLogMath() {
        const vin = parseFloat(gainVin.value) || 0.1;
        const vout = parseFloat(gainVout.value) || 1;
        const gainDb = calculateDbGain(vin, vout);
        resGainDb.textContent = `${gainDb.toFixed(2)} dB`;

        try {
            const hconc = parseFloat(phHconc.value) || 1e-7;
            const ph = calculatePh(hconc);
            resPhVal.textContent = ph.toFixed(2);
            if (ph >= 7.35 && ph <= 7.45) {
                resPhVal.className = "color-green";
            } else {
                resPhVal.className = "color-red";
            }
        } catch (e) {
            resPhVal.textContent = "Inválido";
            resPhVal.className = "color-red";
        }
    }

    [gainVin, gainVout, phHconc].forEach(el => {
        el.addEventListener("input", runLogMath);
    });

    // =========================================================================
    // PRESETS LOADING (Módulo 1 Payload configurations)
    // =========================================================================

    function selectPreset(type) {
        [presetBP, presetHR, presetSpO2, presetCorrupted].forEach(btn => btn.classList.remove("active"));

        if (type === "bp") {
            presetBP.classList.add("active");
            // Setup sliders
            sliderAdcBits.value = 10;
            sliderVref.value = 3300;
            sliderGain.value = 0.100;
            sliderOffset.value = 0;
            
            // Build valid hex packet for BP
            // Payload ID=0x10, N=10 samples, and 10 values: 248, 270, 310, 350, 372, 355, 330, 290, 260, 248
            const payload = [
                0x10, 0x0A,
                0x00, 0xF8, 0x01, 0x0E, 0x01, 0x36, 0x01, 0x5E, 0x01, 0x74, 
                0x01, 0x63, 0x01, 0x4A, 0x01, 0x22, 0x01, 0x04, 0x00, 0xF8
            ];
            hexInput.value = buildHexPacket(0x10, payload);

        } else if (type === "hr") {
            presetHR.classList.add("active");
            sliderAdcBits.value = 10;
            sliderVref.value = 3300;
            sliderGain.value = 0.060;
            sliderOffset.value = 40;

            // Payload ID=0x20, N=1, value: 165
            const payload = [0x20, 0x01, 0x00, 0xA5];
            hexInput.value = buildHexPacket(0x20, payload);

        } else if (type === "spo2") {
            presetSpO2.classList.add("active");
            sliderAdcBits.value = 10;
            sliderVref.value = 3300;
            sliderGain.value = 50.0 / 3000.0;
            sliderOffset.value = 50;

            // Payload ID=0x30, N=1, value: 893
            const payload = [0x30, 0x01, 0x03, 0x7D];
            hexInput.value = buildHexPacket(0x30, payload);

        } else if (type === "corrupted") {
            presetCorrupted.classList.add("active");
            // Same as SpO2 but corrupt the checksum manually
            const payload = [0x30, 0x01, 0x03, 0x7D];
            const validHex = buildHexPacket(0x30, payload);
            const bytes = hexToBytes(validHex);
            bytes[bytes.length - 2] = (bytes[bytes.length - 2] + 1) % 11; // alter checksum
            
            hexInput.value = bytes.map(b => b.toString(16).padStart(2, '0').toUpperCase()).join(" ");
        }

        updateSliderLabels();
        runPipeline();
    }

    presetBP.addEventListener("click", () => selectPreset("bp"));
    presetHR.addEventListener("click", () => selectPreset("hr"));
    presetSpO2.addEventListener("click", () => selectPreset("spo2"));
    presetCorrupted.addEventListener("click", () => selectPreset("corrupted"));

    // Copy to clipboard
    btnCopyJson.addEventListener("click", () => {
        const text = fhirJsonOutput.textContent;
        navigator.clipboard.writeText(text).then(() => {
            const originalText = btnCopyJson.innerHTML;
            btnCopyJson.innerHTML = `Copiado!`;
            setTimeout(() => {
                btnCopyJson.innerHTML = originalText;
            }, 1500);
        });
    });

    // --- Init ---
    selectPreset("bp");
    runLogMath();

});
