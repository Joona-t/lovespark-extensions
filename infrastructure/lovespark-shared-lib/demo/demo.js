/* demo.js — demo only: wires the shared theme menu and footer like a real popup. */
'use strict';
if (globalThis.LoveSparkTheme) LoveSparkTheme.init();
document.body.insertAdjacentHTML('beforeend', LoveSparkFooter.render());
const count = document.getElementById('count');
if (count && globalThis.LoveSparkPopup) LoveSparkPopup.animateCount(count, 0, 42);
const day = document.getElementById('day');
if (day && globalThis.LoveSparkDay) day.textContent = LoveSparkDay.todayKey();
