/**
 * AQAR CRM - PWA Controller & Installer
 * Handles Service Worker registration, install prompts, iOS guidance, and network state.
 */

(function() {
  'use strict';

  let deferredPrompt = null;

  // 1. REGISTER SERVICE WORKER
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', function() {
      navigator.serviceWorker.register('/sw.js', { scope: '/' })
        .then(function(registration) {
          console.log('[PWA] Service Worker registered successfully with scope:', registration.scope);
          
          // Check for service worker updates
          registration.onupdatefound = function() {
            const installingWorker = registration.installing;
            if (installingWorker) {
              installingWorker.onstatechange = function() {
                if (installingWorker.state === 'installed' && navigator.serviceWorker.controller) {
                  console.log('[PWA] New version of AQAR CRM is available.');
                  showUpdateToast();
                }
              };
            }
          };
        })
        .catch(function(error) {
          console.warn('[PWA] Service Worker registration failed:', error);
        });
    });
  }

  // 2. DETECT BEFOREINSTALLPROMPT (Android / Chrome / Edge)
  window.addEventListener('beforeinstallprompt', function(e) {
    // Prevent default mini-infobar
    e.preventDefault();
    deferredPrompt = e;
    console.log('[PWA] App install prompt ready');

    // Show Install App buttons / banners in UI
    toggleInstallButtons(true);
  });

  // 3. HANDLE APP INSTALLED
  window.addEventListener('appinstalled', function(evt) {
    console.log('[PWA] AQAR CRM was successfully installed');
    deferredPrompt = null;
    toggleInstallButtons(false);
    showToast('🎉 تم تثبيت تطبيق عقار CRM بنجاح على جهازك!', 'success');
  });

  // 4. TRIGGER APP INSTALLATION
  window.installPWA = async function() {
    // Check if iOS
    const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent) && !window.MSStream;
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;

    if (isIOS && !isStandalone) {
      // Open iOS guide modal
      const iosModal = new bootstrap.Modal(document.getElementById('pwaIosModal') || createIosGuideModal());
      iosModal.show();
      return;
    }

    if (!deferredPrompt) {
      if (isStandalone) {
        showToast('التطبيق مثبت بالفعل على جهازك وتعمل الآن من خلاله.', 'info');
      } else {
        showToast('يمكنك تثبيت التطبيق من خيارات المتصفح (إضافة إلى الشاشة الرئيسية).', 'info');
      }
      return;
    }

    // Show native prompt
    deferredPrompt.prompt();
    const { outcome } = await deferredPrompt.userChoice;
    console.log(`[PWA] User response to the install prompt: ${outcome}`);
    if (outcome === 'accepted') {
      deferredPrompt = null;
      toggleInstallButtons(false);
    }
  };

  // 5. TOGGLE INSTALL BUTTONS & SHOW SMART PROMPT IN UI
  function toggleInstallButtons(show) {
    const installElements = document.querySelectorAll('.pwa-install-btn, #pwaInstallBanner');
    installElements.forEach(el => {
      if (show) {
        el.classList.remove('d-none');
      } else {
        el.classList.add('d-none');
      }
    });

    if (show) {
      setTimeout(showFloatingBanner, 1500);
    } else {
      const banner = document.getElementById('pwaFloatingBanner');
      if (banner) banner.remove();
    }
  }

  // 6. SHOW / HIDE SMART FLOATING PROMPT BANNER
  function showFloatingBanner() {
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
    if (isStandalone) return;

    if (sessionStorage.getItem('pwa_banner_dismissed') === '1') return;

    let banner = document.getElementById('pwaFloatingBanner');
    if (!banner) {
      const bannerHtml = `
        <div id="pwaFloatingBanner" class="pwa-floating-banner" dir="rtl">
          <div class="pwa-floating-banner__content">
            <div class="pwa-floating-banner__icon">
              <img src="/static/icons/icon-96x96.png" alt="AQAR CRM">
            </div>
            <div class="pwa-floating-banner__info">
              <strong class="pwa-floating-banner__title">تطبيق عقار CRM</strong>
              <span class="pwa-floating-banner__desc">ثبّت التطبيق لتجربة أسرع بدون متصفح</span>
            </div>
          </div>
          <div class="pwa-floating-banner__actions">
            <button type="button" class="btn-install" onclick="installPWA()">
              <i class="bi bi-download me-1"></i> تثبيت
            </button>
            <button type="button" class="btn-close-pwa" onclick="dismissPWABanner()" title="إغلاق">
              <i class="bi bi-x-lg"></i>
            </button>
          </div>
        </div>`;
      document.body.insertAdjacentHTML('beforeend', bannerHtml);
    }
  }

  window.dismissPWABanner = function() {
    const banner = document.getElementById('pwaFloatingBanner');
    if (banner) {
      banner.style.transition = 'all 0.3s ease';
      banner.style.opacity = '0';
      banner.style.transform = 'translateY(40px)';
      setTimeout(() => banner.remove(), 300);
    }
    sessionStorage.setItem('pwa_banner_dismissed', '1');
  };

  // 6. NETWORK STATUS MONITORING
  window.addEventListener('offline', function() {
    showToast('⚠️ انقطع الاتصال بالإنترنت - يتم العمل الآن في وضع عدم الاتصال.', 'warning');
    document.body.classList.add('pwa-offline');
  });

  window.addEventListener('online', function() {
    showToast('✅ تم استعادة الاتصال بالإنترنت بنجاح.', 'success');
    document.body.classList.remove('pwa-offline');
  });

  // 7. TOAST HELPER
  function showToast(message, type) {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const bgClass = type === 'warning' ? 'bg-warning text-dark' : type === 'success' ? 'bg-success text-white' : 'bg-primary text-white';
    const icon = type === 'warning' ? 'bi-wifi-off' : type === 'success' ? 'bi-wifi' : 'bi-app-indicator';

    const toastHtml = `
      <div class="toast align-items-center ${bgClass} border-0 shadow-lg show rounded-4 mb-2" role="alert" aria-live="assertive" aria-atomic="true">
        <div class="d-flex p-2 align-items-center">
          <div class="toast-body flex-fill fw-medium">
            <i class="bi ${icon} me-1"></i> ${message}
          </div>
          <button type="button" class="btn-close ${type !== 'warning' ? 'btn-close-white' : ''} me-2 m-auto" data-bs-dismiss="toast" aria-label="Close"></button>
        </div>
      </div>`;
    
    container.insertAdjacentHTML('beforeend', toastHtml);
    const newToast = container.lastElementChild;
    setTimeout(() => { newToast?.remove(); }, 5000);
  }

  function showUpdateToast() {
    const container = document.getElementById('toastContainer');
    if (!container) return;

    const toastHtml = `
      <div class="toast align-items-center bg-dark text-white border-0 shadow-lg show rounded-4 mb-2" role="alert" style="z-index: 1090;">
        <div class="d-flex p-3 align-items-center">
          <div class="toast-body flex-fill">
            <strong class="d-block text-warning mb-1"><i class="bi bi-arrow-clockwise me-1"></i> يتوفر تحديث جديد!</strong>
            <span class="small">تم تحديث النظام، اضغط لإعادة التحميل.</span>
          </div>
          <button type="button" class="btn btn-sm btn-primary rounded-pill px-3 me-2" onclick="window.location.reload()">تحديث</button>
        </div>
      </div>`;
    container.insertAdjacentHTML('beforeend', toastHtml);
  }

  // 8. CREATE IOS GUIDE MODAL DYNAMICALLY
  function createIosGuideModal() {
    let modalEl = document.getElementById('pwaIosModal');
    if (modalEl) return modalEl;

    const html = `
      <div class="modal fade" id="pwaIosModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-dialog-centered">
          <div class="modal-content border-0 shadow-lg rounded-4 overflow-hidden text-end" dir="rtl">
            <div class="modal-header border-0 bg-primary text-white p-4">
              <div class="d-flex align-items-center gap-3">
                <div class="rounded-circle bg-white bg-opacity-20 p-2 d-flex align-items-center justify-content-center" style="width:48px;height:48px;">
                  <i class="bi bi-apple fs-3 text-white"></i>
                </div>
                <div>
                  <h5 class="modal-title fw-bold mb-1">تثبيت التطبيق على الآيفون (iOS)</h5>
                  <p class="small text-white-50 mb-0">خطوات بسيطة لتثبيت عقار CRM على شاشتك الرئيسية</p>
                </div>
              </div>
              <button type="button" class="btn-close btn-close-white ms-0 me-auto" data-bs-dismiss="modal" aria-label="Close"></button>
            </div>
            <div class="modal-body p-4">
              <div class="d-flex align-items-start gap-3 mb-3 p-3 rounded-3 bg-light">
                <div class="rounded-circle bg-primary text-white d-flex align-items-center justify-content-center flex-shrink-0" style="width:32px;height:32px;font-weight:bold;">1</div>
                <div>
                  <strong class="d-block text-dark mb-1">اضغط على زر المشاركة (Share)</strong>
                  <p class="small text-muted mb-0">الموجود في شريط الأدوات أسفل متصفح Safari <i class="bi bi-box-arrow-up text-primary fs-6"></i></p>
                </div>
              </div>
              <div class="d-flex align-items-start gap-3 mb-3 p-3 rounded-3 bg-light">
                <div class="rounded-circle bg-primary text-white d-flex align-items-center justify-content-center flex-shrink-0" style="width:32px;height:32px;font-weight:bold;">2</div>
                <div>
                  <strong class="d-block text-dark mb-1">اختر "إضافة إلى الشاشة الرئيسية"</strong>
                  <p class="small text-muted mb-0">مرر للأسفل واضغط على <strong class="text-dark">"Add to Home Screen <i class="bi bi-plus-square text-primary"></i>"</strong></p>
                </div>
              </div>
              <div class="d-flex align-items-start gap-3 p-3 rounded-3 bg-light">
                <div class="rounded-circle bg-primary text-white d-flex align-items-center justify-content-center flex-shrink-0" style="width:32px;height:32px;font-weight:bold;">3</div>
                <div>
                  <strong class="d-block text-dark mb-1">اضغط "إضافة (Add)" في الأعلى</strong>
                  <p class="small text-muted mb-0">سيظهر التطبيق فوراً كأيقونة على شاشة هاتفك مع كامل إمكانيات التطبيق الأصلي.</p>
                </div>
              </div>
            </div>
            <div class="modal-footer border-0 p-3 bg-light">
              <button type="button" class="btn btn-primary rounded-pill px-4 w-100" data-bs-dismiss="modal">فهمت، شكراً لك</button>
            </div>
          </div>
        </div>
      </div>`;
    
    document.body.insertAdjacentHTML('beforeend', html);
    return document.getElementById('pwaIosModal');
  }

  // Initial check on load for all browsers / devices
  document.addEventListener('DOMContentLoaded', function() {
    const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
    if (!isStandalone) {
      toggleInstallButtons(true);
    }
  });

})();
