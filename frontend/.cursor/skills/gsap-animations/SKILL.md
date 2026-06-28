---
name: gsap-animations
description: Делает плавные производительные анимации на GSAP. Use when добавляешь/правишь анимации, transitions, scroll-эффекты, entrance/hover/stagger, timelines, параллакс. Covers GSAP core, timeline, ScrollTrigger, React (useGSAP), performance, prefers-reduced-motion.
---
# Анимации на GSAP
GSAP с 2025 полностью бесплатный, все плагины тоже. Установка: npm i gsap (+ @gsap/react для React); плагины через gsap.registerPlugin(ScrollTrigger).
Core: gsap.to/from/fromTo({ x, y, scale, opacity, duration, ease:"power2.out" }); stagger для каскада.
Timeline: gsap.timeline({defaults:{ease,duration}}).from(...).from(..., "-=0.3").from(..., "<").
ScrollTrigger: scrollTrigger:{ trigger, start:"top 80%", toggleActions:"play none none reverse" }; scrub/pin для параллакса/пиннинга.
React: useGSAP(()=>{...},{scope:ref}) — сам делает cleanup. Без React — gsap.context + ctx.revert() при удалении.
Performance (жёстко): анимируй только transform (x/y/scale/rotate) и opacity, НЕ width/height/top/left/margin; will-change точечно.
Доступность: gsap.matchMedia() + "(prefers-reduced-motion: no-preference)"; для reduced-motion — мгновенное финальное состояние без движения.
Правила: осмысленный easing; каждую анимацию проверяй в браузере (skill playwright-check); чисти timeline/ScrollTrigger при размонтировании.
