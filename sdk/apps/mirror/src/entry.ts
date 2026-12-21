const environment = new URLSearchParams(location.search).get('environment');
if (environment !== null) {
  document.body.replaceChildren();
  void import('./viewer/local').then(({ mount }) => mount(environment)).catch(() => {
    document.body.textContent = 'Could not load the environment viewer. Reload to try again.';
  });
} else {
  void import('./main');
}
