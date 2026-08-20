/**
 * AQAR CRM - VoIP & Softphone In-Browser Controller.
 * Handles Click-to-Call, Keypad, Call Timer, Screen Pop-ups, Mute, Hold, and Hangup.
 */
(function () {
    'use strict';

    class SoftphoneController {
        constructor() {
            this.currentCallId = null;
            this.activeLeadId = null;
            this.activeNumber = null;
            this.timerInterval = null;
            this.secondsElapsed = 0;
            this.isMuted = false;
            this.isOnHold = false;
            this.incomingModalInstance = null;
        }

        getCsrfToken() {
            return document.querySelector('[name=csrfmiddlewaretoken]')?.value ||
                   document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') ||
                   (document.cookie.match(/csrftoken=([^;]+)/) || [])[1] || '';
        }

        toggleDialer() {
            const win = document.getElementById('voipDialerWindow');
            if (!win) return;
            win.classList.toggle('d-none');
        }

        pressDigit(digit) {
            const input = document.getElementById('voipDialInput');
            if (input) {
                input.value += digit;
                this.playTone();
            }
        }

        backspaceDigit() {
            const input = document.getElementById('voipDialInput');
            if (input && input.value.length > 0) {
                input.value = input.value.slice(0, -1);
            }
        }

        playTone() {
            // Web Audio API short beep tone for DTMF
            try {
                const ctx = new (window.AudioContext || window.webkitAudioContext)();
                const osc = ctx.createOscillator();
                const gain = ctx.createGain();
                osc.type = 'sine';
                osc.frequency.value = 800;
                gain.gain.value = 0.05;
                osc.connect(gain);
                gain.connect(ctx.destination);
                osc.start();
                setTimeout(() => { osc.stop(); ctx.close(); }, 80);
            } catch (e) {
                // AudioContext not allowed before user gesture
            }
        }

        makeCall(phoneNumber, leadId = null, leadName = null) {
            if (!phoneNumber) return;
            
            // Open softphone window
            const win = document.getElementById('voipDialerWindow');
            if (win) win.classList.remove('d-none');

            // Switch to active screen
            this.showActiveScreen(leadName || phoneNumber, phoneNumber);

            // Send API Request
            fetch('/voip/call/initiate/?phone=' + encodeURIComponent(phoneNumber) + (leadId ? '&lead_id=' + leadId : ''), {
                method: 'GET',
                headers: {
                    'X-Requested-With': 'XMLHttpRequest'
                }
            })
            .then(r => r.json())
            .then(res => {
                if (res.status === 'success') {
                    this.currentCallId = res.call_id;
                    this.activeLeadId = leadId;
                    this.activeNumber = phoneNumber;
                    this.startTimer();
                } else {
                    alert('خطأ في الاتصال: ' + (res.message || 'فشل بدء المكالمة'));
                    this.showIdleScreen();
                }
            })
            .catch(err => {
                console.error('Call initiation error:', err);
                alert('حدث خطأ أثناء الاتصال بالخادم.');
                this.showIdleScreen();
            });
        }

        startCallFromInput() {
            const input = document.getElementById('voipDialInput');
            if (input && input.value.trim()) {
                this.makeCall(input.value.trim());
            }
        }

        startTimer() {
            this.stopTimer();
            this.secondsElapsed = 0;
            this.updateTimerDisplay();

            const badge = document.getElementById('voipLauncherBadge');
            if (badge) badge.classList.remove('d-none');

            this.timerInterval = setInterval(() => {
                this.secondsElapsed++;
                this.updateTimerDisplay();
            }, 1000);
        }

        stopTimer() {
            if (this.timerInterval) {
                clearInterval(this.timerInterval);
                this.timerInterval = null;
            }
            const badge = document.getElementById('voipLauncherBadge');
            if (badge) badge.classList.add('d-none');
        }

        updateTimerDisplay() {
            const el = document.getElementById('voipCallTimer');
            if (!el) return;
            const mins = Math.floor(this.secondsElapsed / 60);
            const secs = this.secondsElapsed % 60;
            el.innerText = (mins < 10 ? '0' : '') + mins + ':' + (secs < 10 ? '0' : '') + secs;
        }

        showActiveScreen(name, number) {
            const idle = document.getElementById('voipIdleScreen');
            const active = document.getElementById('voipActiveScreen');
            if (idle) idle.classList.add('d-none');
            if (active) active.classList.remove('d-none');

            const nameEl = document.getElementById('voipActiveTargetName');
            const numEl = document.getElementById('voipActiveTargetNumber');
            if (nameEl) nameEl.innerText = name;
            if (numEl) numEl.innerText = number;
        }

        showIdleScreen() {
            this.stopTimer();
            const idle = document.getElementById('voipIdleScreen');
            const active = document.getElementById('voipActiveScreen');
            if (idle) idle.classList.remove('d-none');
            if (active) active.classList.add('d-none');
            this.currentCallId = null;
        }

        hangupCall() {
            const notes = document.getElementById('voipCallNotesInput')?.value || '';
            const duration = this.secondsElapsed;
            const callId = this.currentCallId;

            this.stopTimer();
            this.showIdleScreen();

            if (callId) {
                fetch('/voip/call/hangup/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'X-CSRFToken': this.getCsrfToken()
                    },
                    body: `call_id=${encodeURIComponent(callId)}&duration_seconds=${duration}&status=answered&notes=${encodeURIComponent(notes)}`
                })
                .then(r => r.json())
                .then(res => {
                    console.log('Call hangup logged:', res);
                    // Refresh if in lead detail page to reflect call log
                    if (window.location.pathname.includes('/leads/')) {
                        const tabBtn = document.querySelector('[data-bs-target="#tab-voip-calls"]');
                        if (tabBtn) tabBtn.click();
                    }
                })
                .catch(err => console.error('Hangup log error:', err));
            }
        }

        toggleMute() {
            this.isMuted = !this.isMuted;
            const btn = document.getElementById('voipMuteBtn');
            if (btn) {
                if (this.isMuted) {
                    btn.classList.replace('btn-outline-secondary', 'btn-danger');
                    btn.innerHTML = '<i class="bi bi-mic-mute-fill"></i>';
                } else {
                    btn.classList.replace('btn-danger', 'btn-outline-secondary');
                    btn.innerHTML = '<i class="bi bi-mic-fill"></i>';
                }
            }
        }

        toggleHold() {
            this.isOnHold = !this.isOnHold;
            const btn = document.getElementById('voipHoldBtn');
            if (btn) {
                if (this.isOnHold) {
                    btn.classList.replace('btn-outline-secondary', 'btn-warning');
                } else {
                    btn.classList.replace('btn-warning', 'btn-outline-secondary');
                }
            }
        }

        triggerIncomingPopUp(data) {
            const modalEl = document.getElementById('incomingCallModal');
            if (!modalEl) return;

            const nameEl = document.getElementById('incLeadName');
            const numEl = document.getElementById('incCallerNumber');
            if (nameEl) nameEl.innerText = data.lead_name || 'عميل اتصال وارد';
            if (numEl) numEl.innerText = data.caller_number || '';

            this.pendingIncomingData = data;
            
            if (typeof bootstrap !== 'undefined') {
                this.incomingModalInstance = new bootstrap.Modal(modalEl);
                this.incomingModalInstance.show();
            }
        }

        answerIncomingCall() {
            if (this.incomingModalInstance) {
                this.incomingModalInstance.hide();
            }
            if (this.pendingIncomingData) {
                const d = this.pendingIncomingData;
                this.currentCallId = d.call_id;
                this.activeLeadId = d.lead_id;
                this.activeNumber = d.caller_number;
                
                const win = document.getElementById('voipDialerWindow');
                if (win) win.classList.remove('d-none');
                
                this.showActiveScreen(d.lead_name || d.caller_number, d.caller_number);
                this.startTimer();
            }
        }

        declineIncomingCall() {
            if (this.incomingModalInstance) {
                this.incomingModalInstance.hide();
            }
            if (this.pendingIncomingData && this.pendingIncomingData.call_id) {
                fetch('/voip/call/hangup/', {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/x-www-form-urlencoded',
                        'X-CSRFToken': this.getCsrfToken()
                    },
                    body: `call_id=${encodeURIComponent(this.pendingIncomingData.call_id)}&duration_seconds=0&status=missed`
                });
            }
            this.pendingIncomingData = null;
        }
    }

    // Expose global instance
    window.AQARVoIP = new SoftphoneController();

})();
