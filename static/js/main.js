/**
 * Vita Blood Bank - Interactive Frontend JavaScript
 */

document.addEventListener('DOMContentLoaded', function () {
  // 1. Mobile Menu Toggle
  const mobileBtn = document.querySelector('.mobile-menu-btn');
  const navLinks = document.querySelector('.nav-links');
  if (mobileBtn && navLinks) {
    mobileBtn.addEventListener('click', function () {
      navLinks.classList.toggle('open');
    });
  }

  // 2. Alert Dismissal
  const alertCloseBtns = document.querySelectorAll('.alert-close');
  alertCloseBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const alert = this.closest('.alert');
      if (alert) {
        alert.style.opacity = '0';
        alert.style.transform = 'translateY(-10px)';
        setTimeout(() => alert.remove(), 250);
      }
    });
  });

  // Auto-dismiss info alerts after 6 seconds
  setTimeout(function () {
    const alerts = document.querySelectorAll('.alert-info, .alert-success');
    alerts.forEach(function (alert) {
      alert.style.opacity = '0';
      setTimeout(() => alert.remove(), 400);
    });
  }, 6000);

  // 3. Copy Token to Clipboard
  const copyTokenBtns = document.querySelectorAll('.btn-copy-token');
  copyTokenBtns.forEach(function (btn) {
    btn.addEventListener('click', function () {
      const token = this.getAttribute('data-token');
      if (token) {
        navigator.clipboard.writeText(token).then(function () {
          const origText = btn.innerHTML;
          btn.innerHTML = 'Copied!';
          btn.classList.add('btn-success');
          btn.classList.remove('btn-outline-primary');
          setTimeout(function () {
            btn.innerHTML = origText;
            btn.classList.remove('btn-success');
            btn.classList.add('btn-outline-primary');
          }, 2000);
        }).catch(function () {
          alert('Token: ' + token);
        });
      }
    });
  });

  // 4. Client-side Table Filter helper
  const filterInputs = document.querySelectorAll('[data-table-filter]');
  filterInputs.forEach(function (input) {
    input.addEventListener('keyup', function () {
      const targetTableId = this.getAttribute('data-table-filter');
      const table = document.getElementById(targetTableId);
      if (!table) return;
      const filterValue = this.value.toLowerCase();
      const rows = table.querySelectorAll('tbody tr');
      rows.forEach(function (row) {
        const text = row.textContent.toLowerCase();
        row.style.display = text.includes(filterValue) ? '' : 'none';
      });
    });
  });
});
