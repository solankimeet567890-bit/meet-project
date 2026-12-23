/**
 * BloodLink Donor Portal - Interactive Client Enhancements
 * Handles show/hide password toggles, password strength meter,
 * avatar preview, and blood group change verification notice.
 */

document.addEventListener('DOMContentLoaded', () => {
  initPasswordToggles();
  initPasswordStrengthMeter();
  initAvatarPreview();
  initBloodGroupChangeNotice();
});

function initPasswordToggles() {
  const buttons = document.querySelectorAll('[data-toggle-password]');
  buttons.forEach((btn) => {
    btn.addEventListener('click', () => {
      const targetId = btn.getAttribute('data-toggle-password');
      const input = document.getElementById(targetId);
      if (!input) return;

      const isHidden = input.getAttribute('type') === 'password';
      input.setAttribute('type', isHidden ? 'text' : 'password');

      const icon = btn.querySelector('i');
      if (icon) {
        icon.classList.toggle('bi-eye', !isHidden);
        icon.classList.toggle('bi-eye-slash', isHidden);
      }
      btn.setAttribute('aria-label', isHidden ? 'Hide password' : 'Show password');
    });
  });
}

function initPasswordStrengthMeter() {
  const passwordInput = document.querySelector('[data-strength-input]');
  if (!passwordInput) return;

  const confirmInputId = passwordInput.getAttribute('data-confirm-target');
  const confirmInput = confirmInputId ? document.getElementById(confirmInputId) : null;
  const fillEl = document.getElementById('passwordStrengthFill');
  const labelEl = document.getElementById('passwordStrengthLabel');
  const matchFeedbackEl = document.getElementById('passwordMatchFeedback');

  const rules = {
    length: (v) => v.length >= 8,
    upper: (v) => /[A-Z]/.test(v),
    lower: (v) => /[a-z]/.test(v),
    number: (v) => /[0-9]/.test(v),
    special: (v) => /[^A-Za-z0-9]/.test(v),
  };

  function evaluateStrength(value) {
    let score = 0;
    Object.entries(rules).forEach(([key, testFn]) => {
      const passed = testFn(value);
      if (passed) score += 1;

      const ruleEl = document.querySelector(`[data-strength-rule="${key}"]`);
      if (ruleEl) {
        ruleEl.classList.toggle('met', passed);
        const icon = ruleEl.querySelector('i');
        if (icon) {
          icon.className = passed
            ? 'bi bi-check-circle-fill text-success me-1'
            : 'bi bi-circle text-muted me-1';
        }
      }
    });

    if (!fillEl || !labelEl) return;

    if (!value) {
      fillEl.style.width = '0%';
      fillEl.style.backgroundColor = '#cbd5e1';
      labelEl.textContent = 'Not entered';
      labelEl.className = 'fw-semibold text-muted';
      return;
    }

    const levels = [
      { width: '20%', color: '#dc2626', text: 'Very Weak', textClass: 'fw-semibold text-danger' },
      { width: '40%', color: '#ea580c', text: 'Weak', textClass: 'fw-semibold text-danger' },
      { width: '60%', color: '#d97706', text: 'Fair', textClass: 'fw-semibold text-warning' },
      { width: '80%', color: '#2563eb', text: 'Good', textClass: 'fw-semibold text-primary' },
      { width: '100%', color: '#16a34a', text: 'Strong', textClass: 'fw-semibold text-success' },
    ];

    const level = levels[Math.max(0, score - 1)];
    fillEl.style.width = level.width;
    fillEl.style.backgroundColor = level.color;
    labelEl.textContent = level.text;
    labelEl.className = level.textClass;
  }

  function evaluateMatch() {
    if (!confirmInput || !matchFeedbackEl) return;
    const p1 = passwordInput.value;
    const p2 = confirmInput.value;

    if (!p2) {
      matchFeedbackEl.textContent = '';
      matchFeedbackEl.className = 'form-text';
      return;
    }

    if (p1 === p2) {
      matchFeedbackEl.innerHTML = '<i class="bi bi-check-circle-fill me-1"></i>Passwords match.';
      matchFeedbackEl.className = 'form-text text-success fw-semibold';
    } else {
      matchFeedbackEl.innerHTML = '<i class="bi bi-exclamation-circle-fill me-1"></i>Passwords do not match yet.';
      matchFeedbackEl.className = 'form-text text-danger fw-semibold';
    }
  }

  passwordInput.addEventListener('input', () => {
    evaluateStrength(passwordInput.value);
    evaluateMatch();
  });

  if (confirmInput) {
    confirmInput.addEventListener('input', evaluateMatch);
  }
}

function initAvatarPreview() {
  const fileInput = document.getElementById('id_profile_picture');
  const previewImg = document.getElementById('profileAvatarPreview');
  const initialsFallback = document.getElementById('profileAvatarInitials');
  const sizeWarning = document.getElementById('avatarSizeWarning');

  if (!fileInput) return;

  fileInput.addEventListener('change', () => {
    const file = fileInput.files && fileInput.files[0];
    if (!file) return;

    if (sizeWarning) {
      const tooLarge = file.size > 2 * 1024 * 1024;
      sizeWarning.classList.toggle('d-none', !tooLarge);
    }

    const reader = new FileReader();
    reader.onload = (e) => {
      if (previewImg) {
        previewImg.src = e.target.result;
        previewImg.classList.remove('d-none');
      }
      if (initialsFallback) {
        initialsFallback.classList.add('d-none');
      }
    };
    reader.readAsDataURL(file);
  });
}

function initBloodGroupChangeNotice() {
  const bgSelect = document.getElementById('id_blood_group');
  const noticeBox = document.getElementById('bloodGroupVerificationNotice');
  if (!bgSelect || !noticeBox) return;

  const originalBg = bgSelect.getAttribute('data-original-bg');
  const toggleNotice = () => {
    const changed = bgSelect.value && originalBg && bgSelect.value !== originalBg;
    noticeBox.classList.toggle('d-none', !changed);
  };

  bgSelect.addEventListener('change', toggleNotice);
  toggleNotice();
}
