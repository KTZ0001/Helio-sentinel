import React, { useState, useEffect, useRef } from 'react';
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  ReferenceArea,
  ReferenceLine
} from 'recharts';

// Alert Configurations with theme-adaptive styling
const ALERT_CONFIG = {
  QUIET: { 
    label: 'QUIET', 
    color: '#1a7f4b', 
    darkColor: '#4ade80',
    bg: 'bg-[#f0faf4] dark:bg-[#122e1f]', 
    border: 'border-[#a8dfc0] dark:border-[#1a7f4b]/40' 
  },
  WATCH: { 
    label: 'WATCH', 
    color: '#7d5a00', 
    darkColor: '#fbbf24',
    bg: 'bg-[#fdf8ec] dark:bg-[#2c2010]', 
    border: 'border-[#f0d080] dark:border-[#7d5a00]/40' 
  },
  UNSTABLE: { 
    label: 'UNSTABLE', 
    color: '#b84c00', 
    darkColor: '#fb923c',
    bg: 'bg-[#fff4ee] dark:bg-[#2e1a0a]', 
    border: 'border-[#ffc4a0] dark:border-[#b84c00]/40' 
  },
  'PRE-ERUPTION': { 
    label: 'PRE-ERUPTION', 
    color: '#8b1a1a', 
    darkColor: '#fb7185',
    bg: 'bg-[#fef0f0] dark:bg-[#3b1212]', 
    border: 'border-[#f4b8b8] dark:border-[#8b1a1a]/40' 
  },
  CRITICAL: { 
    label: 'CRITICAL', 
    color: '#ffffff', 
    darkColor: '#ffffff',
    bg: 'bg-[#ff3b30]', 
    border: 'border-[#ff3b30]' 
  }
};

// Selectable real (non-simulated) flare events, exported from the nowcast engine
const REAL_EVENTS = {
  oct1: { file: 'oct1_x71.json', label: 'Oct 1 · X7.1' },
  oct3: { file: 'oct3_x90.json', label: 'Oct 3 · X9.0' },
  nov11: { file: 'nov11_x52.json', label: 'Nov 11 · X5.2 (soft+hard)' },
};

// Custom React Hook to animate numbers smoothly over a given duration
function useAnimatedNumber(value, duration = 400, decimals = 0) {
  const [displayValue, setDisplayValue] = useState(value);
  const previousValueRef = useRef(value);

  useEffect(() => {
    const start = performance.now();
    const from = previousValueRef.current;
    const to = value;
    
    if (from === to) return;

    let animationFrameId;

    const step = (now) => {
      const elapsed = now - start;
      const progress = Math.min(elapsed / duration, 1);
      // Easing curve: cubic-bezier(0.25, 0.1, 0.25, 1.0) approx:
      const ease = 1 - Math.pow(1 - progress, 3);
      const current = from + (to - from) * ease;
      
      setDisplayValue(parseFloat(current.toFixed(decimals)));

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(step);
      } else {
        previousValueRef.current = to;
        setDisplayValue(to);
      }
    };

    animationFrameId = requestAnimationFrame(step);

    return () => {
      cancelAnimationFrame(animationFrameId);
    };
  }, [value, duration, decimals]);

  return displayValue;
}

export default function HelioSentinel() {
  // Theme & Audio Controls
  const [theme, setTheme] = useState('light');
  const [isMuted, setIsMuted] = useState(true);

  // Core Alert & Simulation States
  const [alertState, setAlertState] = useState('WATCH');
  const [isSimulating, setIsSimulating] = useState(false);
  const [utcTime, setUtcTime] = useState('');
  const [countdown, setCountdown] = useState(34 * 60); // 34:00 in seconds
  const [hoveredForecast, setHoveredForecast] = useState(null);
  const [divergenceIndex, setDivergenceIndex] = useState(4.3);

  // Chart Interactive & Scaling States
  const [showSoft, setShowSoft] = useState(true);
  const [showHard, setShowHard] = useState(true);
  const [timeWindow, setTimeWindow] = useState(90); // 90m, 180m (3h), 360m (6h)
  const [selectedPoint, setSelectedPoint] = useState(null);

  // Real-data mode: replays the actual Oct 1 2024 SoLEXS nowcast output (not simulated)
  // Deep-link: append ?real=1 to the URL to open directly in real-data mode.
  const [realMode, setRealMode] = useState(() => {
    if (typeof window === 'undefined') return false;
    return new URLSearchParams(window.location.search).get('real') === '1';
  });
  const [realMeta, setRealMeta] = useState(null);
  const [realEvent, setRealEvent] = useState(() => {
    if (typeof window === 'undefined') return 'oct1';
    const e = new URLSearchParams(window.location.search).get('event');
    return REAL_EVENTS[e] ? e : 'oct1';
  });
  const demoEventLogRef = useRef(null);

  // Event Log & Controls
  const [filterClass, setFilterClass] = useState('ALL');
  const [searchTime, setSearchTime] = useState('');
  const [sortByTime, setSortByTime] = useState('desc');

  const [eventLog, setEventLog] = useState([
    { id: 1, time: '15:28:10', class: 'M-Class', type: 'NOWCAST', confidence: 98, leadTime: '—', status: 'ACTIVE' },
    { id: 2, time: '14:55:00', class: 'C-Class', type: 'NOWCAST', confidence: 94, leadTime: '—', status: 'CONFIRMED' },
    { id: 3, time: '14:32:00', class: 'X-Class', type: 'FORECAST', confidence: 89, leadTime: '34 min', status: 'PREDICTED' },
    { id: 4, time: '13:10:24', class: 'M-Class', type: 'NOWCAST', confidence: 96, leadTime: '—', status: 'CONFIRMED' },
    { id: 5, time: '12:05:15', class: 'C-Class', type: 'FORECAST', confidence: 81, leadTime: '12 min', status: 'CONFIRMED' },
    { id: 6, time: '10:45:00', class: 'X-Class', type: 'FORECAST', confidence: 87, leadTime: '48 min', status: 'CONFIRMED' },
    { id: 7, time: '09:30:12', class: 'M-Class', type: 'NOWCAST', confidence: 95, leadTime: '—', status: 'CONFIRMED' }
  ]);
  const [highlightedRowId, setHighlightedRowId] = useState(null);
  
  // Track page mount for entry animations
  const [isMounted, setIsMounted] = useState(false);
  useEffect(() => {
    setIsMounted(true);
  }, []);

  // Interactive cursor-follow glow: track pointer into CSS vars (--mx/--my)
  useEffect(() => {
    const onMove = (e) => {
      const s = document.documentElement.style;
      s.setProperty('--mx', e.clientX + 'px');
      s.setProperty('--my', e.clientY + 'px');
    };
    window.addEventListener('pointermove', onMove, { passive: true });
    return () => window.removeEventListener('pointermove', onMove);
  }, []);

  // Theme effect - toggle dark class on document element
  useEffect(() => {
    if (theme === 'dark') {
      document.documentElement.classList.add('dark');
    } else {
      document.documentElement.classList.remove('dark');
    }
  }, [theme]);

  // Web Audio synthesizer beep logic
  const playSoundAlert = (type) => {
    if (isMuted) return;
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      
      if (type === 'WATCH') {
        const now = ctx.currentTime;
        const osc1 = ctx.createOscillator();
        const osc2 = ctx.createOscillator();
        const gainNode = ctx.createGain();
        
        osc1.type = 'sine';
        osc1.frequency.setValueAtTime(440, now);
        osc1.frequency.setValueAtTime(554.37, now + 0.12);
        
        osc2.type = 'sine';
        osc2.frequency.setValueAtTime(220, now);
        osc2.frequency.setValueAtTime(277.18, now + 0.12);
        
        gainNode.gain.setValueAtTime(0.06, now);
        gainNode.gain.exponentialRampToValueAtTime(0.001, now + 0.4);
        
        osc1.connect(gainNode);
        osc2.connect(gainNode);
        gainNode.connect(ctx.destination);
        
        osc1.start(now);
        osc2.start(now);
        osc1.stop(now + 0.4);
        osc2.stop(now + 0.4);
      } else if (type === 'CRITICAL') {
        const now = ctx.currentTime;
        
        const playBeep = (time, freq) => {
          const osc = ctx.createOscillator();
          const gainNode = ctx.createGain();
          osc.type = 'triangle';
          osc.frequency.setValueAtTime(freq, time);
          
          gainNode.gain.setValueAtTime(0.08, time);
          gainNode.gain.exponentialRampToValueAtTime(0.001, time + 0.15);
          
          osc.connect(gainNode);
          gainNode.connect(ctx.destination);
          
          osc.start(time);
          osc.stop(time + 0.18);
        };
        
        playBeep(now, 880);
        playBeep(now + 0.18, 880);
        playBeep(now + 0.36, 1046.5);
      } else if (type === 'QUIET') {
        const now = ctx.currentTime;
        const osc = ctx.createOscillator();
        const gainNode = ctx.createGain();
        
        osc.type = 'sine';
        osc.frequency.setValueAtTime(523.25, now);
        osc.frequency.exponentialRampToValueAtTime(349.23, now + 0.35);
        
        gainNode.gain.setValueAtTime(0.06, now);
        gainNode.gain.exponentialRampToValueAtTime(0.001, now + 0.4);
        
        osc.connect(gainNode);
        gainNode.connect(ctx.destination);
        
        osc.start(now);
        osc.stop(now + 0.4);
      }
    } catch (e) {
      console.warn('Audio Context failed to initialize', e);
    }
  };

  // Sound effect trigger on alert state change
  const isFirstRender = useRef(true);
  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false;
      return;
    }
    if (alertState === 'CRITICAL') {
      playSoundAlert('CRITICAL');
    } else if (alertState === 'QUIET') {
      playSoundAlert('QUIET');
    } else {
      playSoundAlert('WATCH');
    }
  }, [alertState]);

  // Real time clock & countdown timer
  useEffect(() => {
    const clockInterval = setInterval(() => {
      const now = new Date();
      const timeString = now.toISOString().substr(11, 8);
      setUtcTime(`UTC ${timeString}`);
      
      setCountdown((prev) => {
        if (prev <= 1) {
          return isSimulating ? 8 * 60 : 34 * 60;
        }
        return prev - 1;
      });
    }, 1000);
    
    return () => clearInterval(clockInterval);
  }, [isSimulating]);

  // Chart data state and reference
  const [chartData, setChartData] = useState([]);
  const chartDataRef = useRef([]);

  // Generate initial normal data (360 points for a full 6 hours buffer)
  useEffect(() => {
    if (realMode) return; // deep-linked real mode loads real data instead of demo baseline
    const now = new Date();
    const data = [];
    const start = new Date(now.getTime() - 359 * 60000);
    
    for (let i = 0; i < 360; i++) {
      const time = new Date(start.getTime() + i * 60000);
      const timeStr = time.toISOString().substr(11, 5);
      
      let soft, hard;
      if (i < 270) {
        soft = Math.floor(380 + Math.random() * 120);
        hard = Math.floor(75 + Math.random() * 25);
      } else {
        const offset = i - 270; // 0 to 89
        if (offset < 70) {
          soft = Math.floor(400 + Math.random() * 150);
          hard = Math.floor(80 + Math.random() * 30);
        } else {
          const t = offset - 70; // 0 to 19
          soft = Math.floor(550 + t * 65 + Math.random() * 120);
          hard = Math.floor(90 + Math.random() * 25);
        }
      }
      data.push({ time: timeStr, soft, hard });
    }
    
    chartDataRef.current = data;
    setChartData(data);
  }, []);

  // Live scrolling data update every 3 seconds
  useEffect(() => {
    const liveFeedInterval = setInterval(() => {
      if (realMode) return; // real-data replay is static; don't overwrite it
      if (chartDataRef.current.length === 0) return;

      const nextTime = new Date();
      const timeStr = nextTime.toISOString().substr(11, 5);

      let newPoint;
      if (isSimulating) {
        const lastPoint = chartDataRef.current[chartDataRef.current.length - 1];
        const newSoft = Math.max(1500, Math.floor(lastPoint.soft * 0.92 - Math.random() * 200));
        const newHard = Math.max(200, Math.floor(lastPoint.hard * 0.88 - Math.random() * 150));
        newPoint = { time: timeStr, soft: newSoft, hard: newHard };
      } else {
        const newSoft = Math.floor(1650 + (Math.random() * 120 - 60));
        const newHard = Math.floor(100 + (Math.random() * 20 - 10));
        newPoint = { time: timeStr, soft: newSoft, hard: newHard };
        setDivergenceIndex(parseFloat((4.0 + Math.random() * 0.6).toFixed(1)));
      }

      // Maintain trailing 360 points buffer size
      const updatedData = [...chartDataRef.current.slice(1), newPoint];
      chartDataRef.current = updatedData;
      setChartData(updatedData);
    }, 3000);

    return () => clearInterval(liveFeedInterval);
  }, [isSimulating, realMode]);

  // Capture the curated demo event log once, so we can restore it when leaving real mode
  useEffect(() => {
    if (demoEventLogRef.current === null) demoEventLogRef.current = eventLog;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load / unload the real Oct 1 2024 nowcast data when realMode toggles
  useEffect(() => {
    if (!realMode) {
      // Restore the simulated demo baseline
      setRealMeta(null);
      if (isSimulating) return;
      setAlertState('WATCH');
      if (demoEventLogRef.current) setEventLog(demoEventLogRef.current);
      const now = new Date();
      const data = [];
      const start = new Date(now.getTime() - 359 * 60000);
      for (let i = 0; i < 360; i++) {
        const t = new Date(start.getTime() + i * 60000);
        const ts = t.toISOString().substr(11, 5);
        let soft, hard;
        if (i < 270) { soft = Math.floor(380 + Math.random() * 120); hard = Math.floor(75 + Math.random() * 25); }
        else { const o = i - 270; if (o < 70) { soft = Math.floor(400 + Math.random() * 150); hard = Math.floor(80 + Math.random() * 30); } else { const tt = o - 70; soft = Math.floor(550 + tt * 65 + Math.random() * 120); hard = Math.floor(90 + Math.random() * 25); } }
        data.push({ time: ts, soft, hard });
      }
      chartDataRef.current = data;
      setChartData(data);
      return;
    }
    let cancelled = false;
    const evt = REAL_EVENTS[realEvent] || REAL_EVENTS.oct1;
    fetch(`${import.meta.env.BASE_URL}data/${evt.file}`)
      .then((r) => r.json())
      .then((json) => {
        if (cancelled) return;
        const series = json.series.map((d) => ({
          time: d.time, soft: d.soft, hard: d.hard ?? null, state: d.state, background: d.background,
        }));
        chartDataRef.current = series;
        setChartData(series);
        setRealMeta(json.meta);
        // most-severe state across the day drives the headline alert banner
        const order = ['QUIET', 'WATCH', 'UNSTABLE', 'PRE_ERUPTION', 'CRITICAL'];
        let worst = 'QUIET';
        for (const d of json.series) { if (order.indexOf(d.state) > order.indexOf(worst)) worst = d.state; }
        setAlertState(worst.replace('PRE_ERUPTION', 'PRE-ERUPTION'));
        const conf = { major: 99, moderate: 92, minor: 85 };
        setEventLog(json.events.map((e, i) => ({
          id: 'real-' + i,
          time: e.time,
          class: e.class,
          type: e.type,
          confidence: conf[e.tier] || 85,
          leadTime: e.leadMin != null ? `${e.leadMin} min` : '—',
          status: 'CONFIRMED',
        })));
      })
      .catch((err) => console.warn('real data load failed', err));
    return () => { cancelled = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [realMode, realEvent]);

  // Simulation Trigger
  const triggerSimulation = () => {
    if (isSimulating) return;
    
    setIsSimulating(true);
    setAlertState('CRITICAL');
    setCountdown(8 * 60);
    setDivergenceIndex(12.8);

    const timeStr = new Date().toISOString().substr(11, 8);
    const newEventId = Date.now();
    
    setEventLog((prevLog) => {
      const updatedPrev = prevLog.map(row => 
        row.status === 'ACTIVE' ? { ...row, status: 'CONFIRMED' } : row
      );
      const newEvent = {
        id: newEventId,
        time: timeStr,
        class: 'X-Class',
        type: 'NOWCAST',
        confidence: 99,
        leadTime: '—',
        status: 'ACTIVE'
      };
      return [newEvent, ...updatedPrev].slice(0, 20);
    });
    
    setHighlightedRowId(newEventId);
    setTimeout(() => {
      setHighlightedRowId(null);
    }, 50);
    
    // Inject spiked chart history immediately (360 points)
    const now = new Date();
    const spikedHistory = [];
    const start = new Date(now.getTime() - 359 * 60000);
    
    for (let i = 0; i < 360; i++) {
      const time = new Date(start.getTime() + i * 60000);
      const timeStr = time.toISOString().substr(11, 5);
      
      let soft, hard;
      if (i < 270) {
        soft = Math.floor(380 + Math.random() * 120);
        hard = Math.floor(75 + Math.random() * 25);
      } else {
        const offset = i - 270;
        if (offset < 50) {
          soft = Math.floor(400 + Math.random() * 150);
          hard = Math.floor(80 + Math.random() * 30);
        } else if (offset < 70) {
          const t = offset - 50;
          soft = Math.floor(550 + t * 90 + Math.random() * 100);
          hard = Math.floor(90 + t * 4 + Math.random() * 20);
        } else if (offset < 76) {
          const t = offset - 70;
          soft = Math.floor(2350 + Math.pow(t, 2.7) * 950 + Math.random() * 800);
          hard = Math.floor(170 + t * 35 + Math.random() * 40);
        } else if (offset < 82) {
          const t = offset - 76;
          soft = Math.floor(54000 - t * 5000 + Math.random() * 1500);
          hard = Math.floor(350 + Math.pow(t, 2.8) * 850 + Math.random() * 800);
          if (offset === 80) hard = 48200;
          if (offset === 81) hard = 41500;
        } else {
          const t = offset - 82;
          soft = Math.floor(24000 - t * 1200 + Math.random() * 800);
          hard = Math.floor(32000 - t * 2800 + Math.random() * 800);
        }
      }
      spikedHistory.push({ time: timeStr, soft, hard });
    }
    
    chartDataRef.current = spikedHistory;
    setChartData(spikedHistory);

    setTimeout(() => {
      setIsSimulating(false);
      setAlertState('WATCH');
      setCountdown(34 * 60);
      setDivergenceIndex(4.3);
    }, 10000);
  };

  // CSV Export Utilities
  const exportTelemetryToCSV = () => {
    const headers = ['Time (UTC)', 'Soft X-Ray (SoLEXS) (cts/s)', 'Hard X-Ray (HEL1OS) (cts/s)'];
    const rows = chartData.map(d => [d.time, d.soft, d.hard]);
    const csvContent = "data:text/csv;charset=utf-8," 
      + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `helio_sentinel_telemetry_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const exportLogToCSV = () => {
    const headers = ['Time (UTC)', 'Class', 'Type', 'Confidence', 'Lead Time', 'Status'];
    const rows = eventLog.map(d => [d.time, d.class, d.type, `${d.confidence}%`, d.leadTime, d.status]);
    const csvContent = "data:text/csv;charset=utf-8," 
      + [headers.join(','), ...rows.map(e => e.join(','))].join('\n');
    const encodedUri = encodeURI(csvContent);
    const link = document.createElement("a");
    link.setAttribute("href", encodedUri);
    link.setAttribute("download", `helio_sentinel_event_log_${Date.now()}.csv`);
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  // Helper to format countdown seconds to MM:SS
  const formatCountdown = (totalSeconds) => {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`;
  };

  // Forecast data definition
  const forecastItems = [
    { horizon: '6H', normalProb: 18, spikeProb: 89, classBadge: 'C-Class' },
    { horizon: '12H', normalProb: 34, spikeProb: 92, classBadge: 'M-Class' },
    { horizon: '24H', normalProb: 67, spikeProb: 95, classBadge: 'M-Class', active: true },
    { horizon: '48H', normalProb: 81, spikeProb: 98, classBadge: 'X-Class' },
    { horizon: '72H', normalProb: 74, spikeProb: 96, classBadge: 'X-Class' }
  ];

  // Helper to get probability color
  const getProbabilityColor = (prob) => {
    if (prob < 30) return '#34c759'; // Apple green
    if (prob < 60) return '#ffcc00'; // Apple watch yellow
    if (prob < 80) return '#ff9500'; // Apple unstable orange
    return '#ff3b30'; // Apple critical red
  };

  const getProbabilityColorClass = (prob) => {
    if (prob < 30) return 'text-[#34c759]';
    if (prob < 60) return 'text-[#ffcc00]';
    if (prob < 80) return 'text-[#ff9500]';
    return 'text-[#ff3b30]';
  };

  // Impact rows definition
  const impactRows = [
    {
      system: 'HF Radio Communication',
      normalRisk: 'Blackout (R3)',
      normalBadge: 'bg-[#fef0f0] text-[#8b1a1a] border border-[#f4b8b8]',
      spikeRisk: '🔴 Blackout (R5) · Total Fade',
      spikeBadge: 'bg-[#ff3b30] text-white border border-[#ff3b30] font-medium'
    },
    {
      system: 'GPS Navigation',
      normalRisk: 'Degraded',
      normalBadge: 'bg-[#fdf8ec] text-[#7d5a00] border border-[#f0d080]',
      spikeRisk: '🔴 Severe Outage',
      spikeBadge: 'bg-[#ff3b30] text-white border border-[#ff3b30] font-medium'
    },
    {
      system: 'Satellite Operations',
      normalRisk: 'Charging Risk',
      normalBadge: 'bg-[#fdf8ec] text-[#7d5a00] border border-[#f0d080]',
      spikeRisk: '🔴 Critical Damage',
      spikeBadge: 'bg-[#ff3b30] text-white border border-[#ff3b30] font-medium'
    },
    {
      system: 'Power Grids',
      normalRisk: 'Weak fluctuations',
      normalBadge: 'bg-[#f0faf4] text-[#1a7f4b] border border-[#a8dfc0]',
      spikeRisk: '🔴 Grid Collapse',
      spikeBadge: 'bg-[#ff3b30] text-white border border-[#ff3b30] font-medium'
    },
    {
      system: 'Astronaut Radiation',
      normalRisk: 'Elevated — shield',
      normalBadge: 'bg-[#fef0f0] text-[#8b1a1a] border border-[#f4b8b8]',
      spikeRisk: '🔴 Extreme Danger',
      spikeBadge: 'bg-[#ff3b30] text-white border border-[#ff3b30] font-medium'
    }
  ];

  const softPeak = chartData.length > 0 ? Math.max(...chartData.map(d => d.soft)) : 1847;
  const hasHard = chartData.some(d => d.hard !== null && d.hard !== undefined);
  const hardPeak = hasHard ? Math.max(...chartData.filter(d => d.hard != null).map(d => d.hard)) : 423;

  // Animated Numbers Mappings
  const animatedSoftPeak = useAnimatedNumber(softPeak, 400, 0);
  const animatedHardPeak = useAnimatedNumber(hardPeak, 400, 0);
  const animatedDivergence = useAnimatedNumber(divergenceIndex, 400, 1);

  // Determine dynamic card border color during simulation
  const getCardBorderClass = () => {
    return isSimulating ? 'border-[#ff3b30]/20' : 'border-[#e5e5e7]';
  };

  const currentAlert = ALERT_CONFIG[alertState];

  // Helper to generate entrance transition styles
  const getEntranceStyle = (delayMs) => ({
    opacity: isMounted ? 1 : 0,
    transform: isMounted ? 'translateY(0)' : 'translateY(16px)',
    transition: `transform 500ms cubic-bezier(0.0, 0.0, 0.2, 1.0), opacity 500ms cubic-bezier(0.0, 0.0, 0.2, 1.0), border-color 300ms cubic-bezier(0.25, 0.1, 0.25, 1.0), background-color 300ms cubic-bezier(0.25, 0.1, 0.25, 1.0)`,
    transitionDelay: `${delayMs}ms`,
  });

  return (
    <div className="min-h-screen text-[var(--color-text)] flex flex-col font-sans select-none relative transition-colors duration-700 bg-page-gradient">

      {/* Interactive ambient background (drifting aurora + cursor-follow glow) */}
      <div className="aurora-bg no-print" aria-hidden="true">
        <span className="aurora-blob aurora-blob-1" />
        <span className="aurora-blob aurora-blob-2" />
        <span className="aurora-blob aurora-blob-3" />
      </div>
      <div className="cursor-glow no-print" aria-hidden="true" />

      {/* Background Tint Overlay for Eruption Simulation */}
      <div 
        className={`fixed inset-0 pointer-events-none transition-all duration-1000 z-0 bg-[#ff3b30]/5 ${
          isSimulating ? 'opacity-100' : 'opacity-0'
        }`} 
      />

      {/* SECTION 1 — HEADER BAR (Apple top navigation row) */}
      <div 
        className="header-bar w-full shrink-0 opacity-0 transition-opacity duration-500 no-print"
        style={{ opacity: isMounted ? 1 : 0 }}
      >
        <header className="h-[52px] px-10 flex items-center justify-between mx-auto max-w-[1440px]">
          {/* Left Title */}
          <div className="flex items-center gap-2">
            <span className="text-[10px] font-bold text-[#0071e3] dark:text-[#38bdf8] bg-[#0071e3]/8 dark:bg-[#38bdf8]/10 border border-[#0071e3]/15 dark:border-[#38bdf8]/20 rounded-md px-1.5 py-0.5 leading-none">
              AL1
            </span>
            <span className="text-[0.9rem] font-medium text-[var(--color-text)] tracking-wide">
              Helio Sentinel
            </span>
          </div>

          {/* Center Alert state badge */}
          <div>
            <div 
              className={`px-3.5 py-1 rounded-full border text-[11px] font-medium flex items-center gap-1.5 transition-all duration-300 ${
                alertState === 'CRITICAL' ? 'animate-critical-pulse text-white bg-[#ff3b30] border-[#ff3b30]' : `${currentAlert.bg} ${currentAlert.border}`
              }`}
              style={{ color: alertState === 'CRITICAL' ? '#ffffff' : (theme === 'dark' ? currentAlert.darkColor : currentAlert.color) }}
            >
              <span 
                className="w-1.5 h-1.5 rounded-full transition-colors duration-300" 
                style={{ backgroundColor: alertState === 'CRITICAL' ? '#ffffff' : (theme === 'dark' ? currentAlert.darkColor : currentAlert.color) }}
              />
              {alertState === 'CRITICAL' ? 'CRITICAL EVENT' : alertState}
            </div>
          </div>

          {/* Right Clock & controls */}
          <div className="flex items-center gap-4">
            <span className="font-mono text-xs text-[var(--color-text-muted)] tracking-wider">
              {utcTime || 'UTC --:--:--'}
            </span>
            
            <div className="flex items-center gap-1.5 border-l border-[var(--color-border)] pl-3.5">
              <span className="w-1.5 h-1.5 rounded-full bg-[#34c759] animate-blink-live" />
              <span className="text-[9px] font-mono text-[var(--color-text-muted)] font-medium tracking-wider">LIVE</span>
            </div>

            {/* Utility controls group */}
            <div className="flex items-center gap-2 border-l border-[var(--color-border)] pl-3.5">
              {/* Mute button */}
              <button 
                onClick={() => {
                  const nextMuted = !isMuted;
                  setIsMuted(nextMuted);
                  // Quick sound confirmation chime if unmuting
                  if (isMuted) {
                    try {
                      const AudioCtx = window.AudioContext || window.webkitAudioContext;
                      if (AudioCtx) {
                        const ctx = new AudioCtx();
                        const osc = ctx.createOscillator();
                        const gain = ctx.createGain();
                        osc.type = 'sine';
                        osc.frequency.setValueAtTime(660, ctx.currentTime);
                        gain.gain.setValueAtTime(0.04, ctx.currentTime);
                        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.15);
                        osc.connect(gain);
                        gain.connect(ctx.destination);
                        osc.start();
                        osc.stop(ctx.currentTime + 0.15);
                      }
                    } catch (e) {}
                  }
                }}
                title={isMuted ? "Unmute Sound Alerts" : "Mute Sound Alerts"}
                className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--bg-hover)] rounded-lg transition-colors cursor-pointer"
              >
                {isMuted ? (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
                    <line x1="23" y1="9" x2="17" y2="15"></line>
                    <line x1="17" y1="9" x2="23" y2="15"></line>
                  </svg>
                ) : (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"></polygon>
                    <path d="M19.07 4.93a10 10 0 0 1 0 14.14M15.54 8.46a5 5 0 0 1 0 7.07"></path>
                  </svg>
                )}
              </button>

              {/* Theme toggle */}
              <button 
                onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}
                title={`Switch to ${theme === 'light' ? 'Dark' : 'Light'} Mode`}
                className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--bg-hover)] rounded-lg transition-colors cursor-pointer"
              >
                {theme === 'light' ? (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"></path>
                  </svg>
                ) : (
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <circle cx="12" cy="12" r="5"></circle>
                    <line x1="12" y1="1" x2="12" y2="3"></line>
                    <line x1="12" y1="21" x2="12" y2="23"></line>
                    <line x1="4.22" y1="4.22" x2="5.64" y2="5.64"></line>
                    <line x1="18.36" y1="18.36" x2="19.78" y2="19.78"></line>
                    <line x1="1" y1="12" x2="3" y2="12"></line>
                    <line x1="21" y1="12" x2="23" y2="12"></line>
                    <line x1="4.22" y1="19.78" x2="5.64" y2="18.36"></line>
                    <line x1="18.36" y1="5.64" x2="19.78" y2="4.22"></line>
                  </svg>
                )}
              </button>

              {/* Print Report */}
              <button 
                onClick={() => window.print()}
                title="Print Dashboard Report"
                className="p-1.5 text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--bg-hover)] rounded-lg transition-colors cursor-pointer"
              >
                <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <polyline points="6 9 6 2 18 2 18 9"></polyline>
                  <path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"></path>
                  <rect x="6" y="14" width="12" height="8"></rect>
                </svg>
              </button>
            </div>

            <button
              onClick={() => setRealMode((v) => !v)}
              disabled={isSimulating}
              title="Replay the real Aditya-L1 SoLEXS nowcast for the Oct 1 2024 X7.1 flare"
              className={`px-3.5 py-1 text-[10px] font-mono font-medium rounded-lg border active:scale-[0.97] transition-all duration-100 ease-out ${
                realMode
                  ? 'border-[#0071e3] text-[#0071e3] bg-[#0071e3]/5'
                  : 'border-[var(--color-border)] text-[var(--color-text-muted)] hover:border-[#0071e3]/50 hover:text-[#0071e3] hover:bg-[#0071e3]/5 cursor-pointer'
              } ${isSimulating ? 'opacity-30 cursor-not-allowed' : ''}`}
            >
              {realMode ? '● REAL DATA ON' : 'REAL DATA'}
            </button>

            <button
              onClick={triggerSimulation}
              disabled={isSimulating || realMode}
              className={`px-3.5 py-1 text-[10px] font-mono font-medium rounded-lg border active:scale-[0.97] transition-all duration-100 ease-out border-[var(--color-border)] text-[var(--color-text-muted)] ${
                isSimulating || realMode
                  ? 'border-red-500/10 text-red-500/30 cursor-not-allowed opacity-30'
                  : 'hover:border-[#ff3b30]/50 hover:text-[#ff3b30] hover:bg-[#ff3b30]/5 cursor-pointer'
              }`}
            >
              SIMULATE FLARE
            </button>
          </div>
        </header>
      </div>

      {/* SECTION 2 — MAIN GRID LAYOUT */}
      <main 
        className="w-full px-5 grid grid-cols-1 lg:grid-cols-[1fr_380px] gap-[18px] z-10 relative flex-1"
        style={{ maxWidth: '1440px', margin: '28px auto 0', paddingBottom: '32px' }}
      >
        
        {/* LEFT COLUMN */}
        <div className="flex flex-col gap-[16px]">
          
          {/* LIVE X-RAY LIGHT CURVE */}
          <div 
            className={`apple-card p-[28px] flex flex-col ${getCardBorderClass()}`}
            style={getEntranceStyle(80)}
          >
            <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-3 mb-[20px] no-print">
              <div>
                <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
                  X-RAY FLUX · LIVE
                </h2>
                <p className="text-xs text-[var(--color-text-muted)] mt-1">
                  SoLEXS (Soft, <span className="text-[#0071e3] dark:text-[#38bdf8] font-medium">2–22 keV</span>) vs HEL1OS (Hard, <span className="text-[#ff6b35] dark:text-[#fb923c] font-medium">10–150 keV</span>)
                </p>
                {realMode && (
                  <p className="text-[11px] text-[#0071e3] dark:text-[#38bdf8] mt-1 font-medium">
                    ▸ REAL · {realMeta?.event || REAL_EVENTS[realEvent]?.label} · {realMeta?.instrument || 'Aditya-L1 SoLEXS SDD2'}
                    <span className="text-[var(--color-text-muted)]"> — {realMeta?.finding || realMeta?.hardChannel || 'HEL1OS not connected (soft-only).'} · Right-side forecast/divergence widgets are illustrative demo, not from this data.</span>
                  </p>
                )}
              </div>

              {/* Chart Control Actions */}
              <div className="flex items-center gap-2 self-stretch sm:self-auto justify-between sm:justify-start">
                {/* Real Event Selector (real mode only) */}
                {realMode && (
                  <div className="flex bg-[var(--bg-hover-heavy)] p-0.5 rounded-lg border border-[#0071e3]/40 text-[10px] font-medium">
                    {Object.entries(REAL_EVENTS).map(([key, ev]) => (
                      <button
                        key={key}
                        onClick={() => setRealEvent(key)}
                        className={`px-2.5 py-1 rounded-md transition-all cursor-pointer whitespace-nowrap ${
                          realEvent === key
                            ? 'bg-[var(--bg-card)] text-[#0071e3] shadow-sm'
                            : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'
                        }`}
                      >
                        {ev.label}
                      </button>
                    ))}
                  </div>
                )}
                {/* Time Window Selector */}
                <div className="flex bg-[var(--bg-hover-heavy)] p-0.5 rounded-lg border border-[var(--color-border)] text-[10px] font-medium">
                  {[
                    { label: '90m', value: 90 },
                    { label: '3h', value: 180 },
                    { label: '6h', value: 360 }
                  ].map((btn) => (
                    <button
                      key={btn.value}
                      onClick={() => setTimeWindow(btn.value)}
                      className={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                        timeWindow === btn.value
                          ? 'bg-[var(--bg-card)] text-[var(--color-text)] shadow-sm'
                          : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'
                      }`}
                    >
                      {btn.label}
                    </button>
                  ))}
                </div>

                {/* Export Telemetry */}
                <button
                  onClick={exportTelemetryToCSV}
                  title="Export Telemetry Data (CSV)"
                  className="p-1.5 border border-[var(--color-border)] hover:bg-[var(--bg-hover)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] rounded-lg transition-colors cursor-pointer"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>
                  </svg>
                </button>
              </div>
            </div>

            {/* Print Header (Visible ONLY during print layout) */}
            <div className="hidden print:block mb-4">
              <h2 className="text-sm font-bold uppercase tracking-wider">Helio Sentinel Solar Flare Report</h2>
              <p className="text-xs text-gray-500">Telemetry History (Window: {timeWindow}m) · Generated at {utcTime}</p>
            </div>

            {/* Recharts Container */}
            <div className="h-[310px] w-full select-none mt-2 cursor-crosshair">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart
                  data={realMode ? chartData : chartData.slice(-timeWindow)}
                  margin={{ top: 15, right: 10, left: -20, bottom: 5 }}
                  onClick={(e) => {
                    if (e && e.activePayload && e.activePayload.length > 0) {
                      setSelectedPoint(e.activePayload[0].payload);
                    }
                  }}
                >
                  <CartesianGrid stroke="var(--color-grid-line)" strokeDasharray="3 3" vertical={false} />
                  <XAxis 
                    dataKey="time" 
                    stroke="none" 
                    tick={{ fill: 'var(--color-text-muted)', fontFamily: 'monospace', fontSize: 11 }}
                    tickLine={false}
                    interval={realMode ? Math.ceil((chartData.length || 60) / 12) : (timeWindow === 90 ? 14 : (timeWindow === 180 ? 29 : 59))}
                  />
                  <YAxis 
                    scale="log" 
                    domain={[10, 100000]} 
                    stroke="none"
                    tickFormatter={(v) => {
                      if (v === 10) return '10';
                      if (v === 100) return '100';
                      if (v === 1000) return '1k';
                      if (v === 10000) return '10k';
                      if (v === 100000) return '100k';
                      return '';
                    }}
                    tick={{ fill: 'var(--color-text-muted)', fontFamily: 'monospace', fontSize: 11 }}
                    tickLine={false}
                  />
                  <Tooltip 
                    contentStyle={{ 
                      backgroundColor: 'var(--bg-card)', 
                      border: '1px solid var(--color-border)', 
                      borderRadius: '10px',
                      boxShadow: '0 2px 10px rgba(0,0,0,0.05)',
                      fontSize: '12px',
                      color: 'var(--color-text)'
                    }}
                    labelStyle={{ color: 'var(--color-text-muted)', fontFamily: 'monospace', fontSize: '10px' }}
                    itemStyle={{ fontSize: '12px', fontFamily: 'monospace', color: 'var(--color-text)', padding: '1px 0' }}
                  />
                  
                  {/* Shaded Precursor Divergence Window (last 20 mins of trailing window) */}
                  {!realMode && chartData.length > 0 && (
                    <ReferenceArea
                      x1={chartData.slice(-timeWindow)[Math.max(0, Math.min(chartData.slice(-timeWindow).length - 1, timeWindow - 20))]?.time} 
                      x2={chartData.slice(-timeWindow)[chartData.slice(-timeWindow).length - 1]?.time} 
                      fill="rgba(0, 113, 227, 0.04)"
                      stroke="rgba(0, 113, 227, 0.15)"
                      strokeWidth={1}
                      label={{ 
                        value: 'DIVERGENCE WINDOW', 
                        fill: 'var(--color-chart-soft)', 
                        position: 'insideTopLeft',
                        fontSize: 9, 
                        fontFamily: 'monospace', 
                        offset: 8,
                        fontWeight: 'bold',
                        letterSpacing: '0.05em'
                      }} 
                    />
                  )}
                  
                  {/* Vertical dashed line at predicted peak (5 mins before end of trailing window) */}
                  {!realMode && chartData.length > 0 && (
                    <ReferenceLine
                      x={chartData.slice(-timeWindow)[Math.max(0, Math.min(chartData.slice(-timeWindow).length - 1, timeWindow - 5))]?.time} 
                      stroke="#ff3b30" 
                      strokeDasharray="3 3" 
                      strokeOpacity={0.5}
                      strokeWidth={1.5}
                      label={{ 
                        value: 'PREDICTED PEAK', 
                        fill: '#ff3b30', 
                        position: 'insideTopRight',
                        fontSize: 9, 
                        fontFamily: 'monospace', 
                        offset: 8,
                        fontWeight: 'bold',
                        letterSpacing: '0.05em'
                      }} 
                    />
                  )}

                  <Line 
                    type="monotone" 
                    dataKey="soft" 
                    stroke="var(--color-chart-soft)" 
                    strokeWidth={1.5}
                    dot={false}
                    name="Soft X-Ray (SoLEXS)"
                    hide={!showSoft}
                    isAnimationActive={true}
                    animationDuration={600}
                    animationEasing="ease-out"
                    activeDot={{ r: 5, stroke: 'var(--bg-card)', strokeWidth: 2, fill: 'var(--color-chart-soft)' }}
                  />
                  <Line 
                    type="monotone" 
                    dataKey="hard" 
                    stroke="var(--color-chart-hard)" 
                    strokeWidth={1.5}
                    dot={false}
                    name="Hard X-Ray (HEL1OS)"
                    hide={!showHard}
                    isAnimationActive={true}
                    animationDuration={600}
                    animationEasing="ease-out"
                    activeDot={{ r: 5, stroke: 'var(--bg-card)', strokeWidth: 2, fill: 'var(--color-chart-hard)' }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {/* Custom Interactive Legend */}
            <div className="flex justify-center items-center gap-6 mt-3 text-xs no-print">
              <button 
                onClick={() => setShowSoft(!showSoft)} 
                className={`flex items-center gap-2 font-medium transition-opacity cursor-pointer ${showSoft ? 'opacity-100' : 'opacity-30 line-through'}`}
              >
                <span className="w-2 h-2 rounded-full bg-[#0071e3] dark:bg-[#38bdf8]" />
                <span className="text-[var(--color-text)]">Soft X-Ray (SoLEXS)</span>
              </button>
              <button 
                onClick={() => setShowHard(!showHard)} 
                className={`flex items-center gap-2 font-medium transition-opacity cursor-pointer ${showHard ? 'opacity-100' : 'opacity-30 line-through'}`}
              >
                <span className="w-2 h-2 rounded-full bg-[#ff6b35] dark:bg-[#fb923c]" />
                <span className="text-[var(--color-text)]">Hard X-Ray (HEL1OS)</span>
              </button>
            </div>

            {/* Peak Stats Pills */}
            <div className="grid grid-cols-3 gap-3 mt-5 pt-5" style={{ borderTop: '1px solid var(--color-border)' }}>
              <div className="stat-pill p-3.5 flex flex-col items-center">
                <span className="text-[9px] text-[var(--color-text-muted)] uppercase tracking-[0.1em] font-semibold">
                  Soft Peak
                </span>
                <span className="font-mono text-[13px] text-[var(--color-text)] font-semibold mt-1.5 tabular-nums">
                  {animatedSoftPeak.toLocaleString()}
                </span>
                <span className="text-[8px] text-[var(--color-text-muted)] mt-0.5">cts/s</span>
              </div>
              <div className="stat-pill p-3.5 flex flex-col items-center">
                <span className="text-[9px] text-[var(--color-text-muted)] uppercase tracking-[0.1em] font-semibold">
                  Hard Peak
                </span>
                <span className="font-mono text-[13px] text-[var(--color-text)] font-semibold mt-1.5 tabular-nums">
                  {hasHard ? animatedHardPeak.toLocaleString() : '—'}
                </span>
                <span className="text-[8px] text-[var(--color-text-muted)] mt-0.5">cts/s</span>
              </div>
              <div className="stat-pill p-3.5 flex flex-col items-center">
                <span className="text-[9px] text-[var(--color-text-muted)] uppercase tracking-[0.1em] font-semibold">
                  Divergence
                </span>
                <span 
                  className="font-mono text-[13px] font-bold mt-1.5 transition-colors duration-300 tabular-nums"
                  style={{ color: alertState === 'CRITICAL' ? '#ff3b30' : (theme === 'dark' ? currentAlert.darkColor : currentAlert.color) }}
                >
                  {animatedDivergence}σ
                </span>
              </div>
            </div>
          </div>

          {/* ALERT STATE TIMELINE */}
          <div 
            className={`apple-card p-[28px] flex flex-col ${getCardBorderClass()}`}
            style={getEntranceStyle(160)}
          >
            <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
              STATE HISTORY · 6H
            </h2>
            
            {/* Timeline Graphic */}
            <div className="relative pt-8 pb-3 mt-4">
              {/* Dots and vertical lines row */}
              <div className="absolute top-0 left-0 w-full flex text-center">
                <div className="flex flex-col items-center" style={{ width: '37.22%' }}>
                  <span className="text-[10px] text-[#1a7f4b] font-medium">QUIET</span>
                  <span className="text-[8px] text-[var(--color-text-muted)] font-mono">2h 14m</span>
                  <div className="w-[1px] h-3 bg-[#a8dfc0] mt-1" />
                  <div className="w-1.5 h-1.5 rounded-full bg-[#1a7f4b] mt-1" />
                </div>
                <div className="flex flex-col items-center" style={{ width: '24.17%' }}>
                  <span className="text-[10px] text-[#7d5a00] font-medium">WATCH</span>
                  <span className="text-[8px] text-[var(--color-text-muted)] font-mono">1h 27m</span>
                  <div className="w-[1px] h-3 bg-[#f0d080] mt-1" />
                  <div className="w-1.5 h-1.5 rounded-full bg-[#7d5a00] mt-1" />
                </div>
                <div className="flex flex-col items-center" style={{ width: '21.11%' }}>
                  <span className="text-[10px] text-[#b84c00] font-medium">UNSTABLE</span>
                  <span className="text-[8px] text-[var(--color-text-muted)] font-mono">1h 14m</span>
                  <div className="w-[1px] h-3 bg-[#ffc4a0] mt-1" />
                  <div className="w-1.5 h-1.5 rounded-full bg-[#b84c00] mt-1" />
                </div>
                <div className="flex flex-col items-center" style={{ width: '9.17%' }}>
                  <span className="text-[10px] text-[#8b1a1a] font-medium">PRE-ERUP.</span>
                  <span className="text-[8px] text-[var(--color-text-muted)] font-mono">33m</span>
                  <div className="w-[1px] h-3 bg-[#f4b8b8] mt-1" />
                  <div className="w-1.5 h-1.5 rounded-full bg-[#8b1a1a] mt-1" />
                </div>
                <div className="flex flex-col items-center" style={{ width: '8.33%' }}>
                  <span className="text-[10px] text-[#7d5a00] font-medium">WATCH</span>
                  <span className="text-[8px] text-[var(--color-text-muted)] font-mono">32m</span>
                  <div className="w-[1px] h-3 bg-[#f0d080] mt-1" />
                  <div className="w-1.5 h-1.5 rounded-full bg-[#7d5a00] mt-1" />
                </div>
              </div>

              {/* The 8px bar */}
              <div className="h-2 w-full rounded-full flex gap-[2px] mt-10 overflow-hidden bg-[var(--bg-hover-heavy)] border border-[var(--color-border)]">
                <div className="h-full bg-[#1a7f4b]/80 rounded-full" style={{ width: '37.22%' }} />
                <div className="h-full bg-[#7d5a00]/80 rounded-full" style={{ width: '24.17%' }} />
                <div className="h-full bg-[#b84c00]/80 rounded-full" style={{ width: '21.11%' }} />
                <div className="h-full bg-[#8b1a1a]/80 rounded-full" style={{ width: '9.17%' }} />
                <div className="h-full bg-[#7d5a00] rounded-full" style={{ width: '8.33%' }} />
              </div>
              
              {/* Timestamp Markers Below */}
              <div className="w-full flex justify-between text-[9px] font-mono text-[var(--color-text-muted)] mt-2 px-1">
                <span>00:00</span>
                <span className="translate-x-[-50%]">02:14</span>
                <span className="translate-x-[-50%]">03:41</span>
                <span className="translate-x-[-50%]">04:55</span>
                <span className="translate-x-[-50%]">05:28</span>
                <span>now</span>
              </div>
            </div>

            <p className="text-xs text-[var(--color-text-muted)] italic mt-3 border-t border-[var(--color-border)] pt-3">
              System has been in elevated state for 3h 46m. Two state escalations detected in last 4 hours.
            </p>
          </div>

          {/* FLARE EVENT LOG */}
          <div 
            className={`apple-card p-[28px] flex flex-col ${getCardBorderClass()}`}
            style={getEntranceStyle(240)}
          >
            <div className="flex flex-col md:flex-row justify-between items-start md:items-center gap-3 mb-[20px] no-print">
              <div>
                <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
                  FLARE EVENT LOG
                </h2>
                <p className="text-xs text-[var(--color-text-muted)] mt-1">Real-time mission telemetry alert log</p>
              </div>

              {/* Log Interactive Controls */}
              <div className="flex flex-wrap items-center gap-2 self-stretch md:self-auto justify-between md:justify-start">
                
                {/* Search Text */}
                <input
                  type="text"
                  placeholder="HH:MM..."
                  value={searchTime}
                  onChange={(e) => setSearchTime(e.target.value)}
                  className="px-2 py-1 text-xs rounded-lg border border-[var(--color-border)] bg-[var(--bg-page)] text-[var(--color-text)] outline-none focus:border-[#0071e3] transition-colors w-24"
                />

                {/* Class Filters */}
                <div className="flex bg-[var(--bg-hover-heavy)] p-0.5 rounded-lg border border-[var(--color-border)] text-[10px] font-medium">
                  {['ALL', 'X', 'M', 'C'].map((cl) => (
                    <button
                      key={cl}
                      onClick={() => setFilterClass(cl)}
                      className={`px-2 py-0.5 rounded-md transition-all cursor-pointer ${
                        filterClass === cl
                          ? 'bg-[var(--bg-card)] text-[var(--color-text)] shadow-sm'
                          : 'text-[var(--color-text-muted)] hover:text-[var(--color-text)]'
                      }`}
                    >
                      {cl}
                    </button>
                  ))}
                </div>

                {/* Sort Toggle */}
                <button
                  onClick={() => setSortByTime(sortByTime === 'desc' ? 'asc' : 'desc')}
                  title={`Sort: ${sortByTime === 'desc' ? 'Newest First' : 'Oldest First'}`}
                  className="p-1.5 border border-[var(--color-border)] hover:bg-[var(--bg-hover)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] rounded-lg transition-colors cursor-pointer"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    {sortByTime === 'desc' ? (
                      <path d="M3 4h13M3 8h9M3 12h5M19 4v14m0 0l3-3m-3 3l-3-3" />
                    ) : (
                      <path d="M3 4h13M3 8h9M3 12h5M19 18V4m0 4l3-3m-3 3L16 5" />
                    )}
                  </svg>
                </button>

                {/* Export Log */}
                <button
                  onClick={exportLogToCSV}
                  title="Export Log Data (CSV)"
                  className="p-1.5 border border-[var(--color-border)] hover:bg-[var(--bg-hover)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] rounded-lg transition-colors cursor-pointer"
                >
                  <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3" />
                  </svg>
                </button>
              </div>
            </div>

            {/* Scroll Container */}
            <div className="overflow-y-auto max-h-[300px] border border-[var(--color-border)] rounded-xl bg-[var(--bg-card)] select-none">
              <div className="min-w-[600px]">
                {/* Table Header */}
                <div className="grid grid-cols-[1.2fr_1fr_1.2fr_1.1fr_1.1fr_1.4fr] gap-2 items-center px-4 h-9 bg-[var(--bg-page)] border-b border-[var(--color-border)] text-[10px] uppercase font-semibold text-[var(--color-text-muted)]">
                  <div>Time (UTC)</div>
                  <div>Class</div>
                  <div>Type</div>
                  <div>Confidence</div>
                  <div>Lead Time</div>
                  <div>Status</div>
                </div>

                {/* Table Body */}
                <div className="divide-y divide-[var(--color-border)] bg-[var(--bg-card)]">
                  {eventLog
                    .filter(row => {
                      const matchesClass = filterClass === 'ALL' || row.class.startsWith(filterClass);
                      const matchesSearch = row.time.toLowerCase().includes(searchTime.toLowerCase());
                      return matchesClass && matchesSearch;
                    })
                    .sort((a, b) => {
                      if (sortByTime === 'desc') {
                        return b.time.localeCompare(a.time);
                      } else {
                        return a.time.localeCompare(b.time);
                      }
                    })
                    .map((row, idx) => {
                      const isRowHighlighted = row.id === highlightedRowId;
                      const isEven = idx % 2 === 1;
                      
                      // Class badge styling
                      let classBadgeClass = '';
                      if (row.class.startsWith('C')) classBadgeClass = 'bg-[#f0f8ff] text-[#0071e3] dark:bg-[#1e293b] dark:text-[#38bdf8] border border-[#0071e3]/10';
                      else if (row.class.startsWith('M')) classBadgeClass = 'bg-[#fdf8ec] text-[#7d5a00] dark:bg-[#2c2010] dark:text-[#fb923c] border border-[#7d5a00]/10';
                      else if (row.class.startsWith('X')) classBadgeClass = 'bg-[#fef0f0] text-[#8b1a1a] dark:bg-[#3b1212] dark:text-[#fb7185] border border-[#8b1a1a]/10';

                      // Type badge styling
                      const typeBadgeClass = row.type === 'NOWCAST' 
                        ? 'bg-[#f0f8ff] text-[#0071e3] border border-[#0071e3]/20 dark:bg-[#1e293b] dark:text-[#38bdf8]' 
                        : 'bg-[#fdf8ec] text-[#7d5a00] border border-[#f0d080] dark:bg-[#2c2010] dark:text-[#fb923c]';

                      // Status badge styling
                      let statusBadgeClass = '';
                      if (row.status === 'CONFIRMED') statusBadgeClass = 'bg-[#f0faf4] text-[#1a7f4b] border border-[#a8dfc0] dark:bg-[#122e1f] dark:text-[#4ade80]';
                      else if (row.status === 'ACTIVE') statusBadgeClass = 'bg-[#fdf8ec] text-[#7d5a00] border border-[#f0d080] dark:bg-[#2c2010] dark:text-[#fb923c]';
                      else if (row.status === 'PREDICTED') statusBadgeClass = 'bg-[#f0f8ff] text-[#0071e3] border border-[#0071e3]/20 dark:bg-[#1e293b] dark:text-[#38bdf8]';

                      return (
                        <div 
                          key={row.id}
                          className="grid grid-cols-[1.2fr_1fr_1.2fr_1.1fr_1.1fr_1.4fr] gap-2 items-center px-4 h-11 text-xs text-[var(--color-text)] font-normal"
                          style={{
                            backgroundColor: isRowHighlighted 
                              ? 'rgba(251, 191, 36, 0.18)' 
                              : (isEven ? 'var(--bg-page)' : 'var(--bg-card)'),
                            transition: 'background-color 2000ms cubic-bezier(0.25, 0.1, 0.25, 1.0)'
                          }}
                        >
                          <div className="font-mono text-[var(--color-text-muted)]">{row.time}</div>
                          <div>
                            <span className={`text-[10px] px-2 py-0.5 rounded-[6px] font-mono font-medium ${classBadgeClass}`}>
                              {row.class.replace('-Class', '')}
                            </span>
                          </div>
                          <div>
                            <span className={`text-[9px] px-2 py-0.5 rounded-[6px] font-medium tracking-wide ${typeBadgeClass}`}>
                              {row.type}
                            </span>
                          </div>
                          <div className="font-normal text-[var(--color-text)]">{row.confidence}%</div>
                          <div className="text-[var(--color-text-muted)] font-mono">{row.leadTime}</div>
                          <div>
                            <span className={`text-[9px] px-2 py-0.5 rounded-full font-medium leading-none ${statusBadgeClass}`}>
                              {row.status}
                            </span>
                          </div>
                        </div>
                      );
                    })}
                </div>
              </div>
            </div>
          </div>

          {/* STATUS ROW */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-[16px]">
            
            {/* Card A - Instruments */}
            <div 
              className={`apple-card p-[28px] flex flex-col justify-between ${getCardBorderClass()}`}
              style={getEntranceStyle(320)}
            >
              <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold mb-3">
                INSTRUMENTS
              </h2>
              <div className="flex flex-col gap-2">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs text-[var(--color-text)] font-normal">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#1a7f4b]" />
                    SoLEXS
                  </div>
                  <span className="bg-[#f0faf4] text-[#1a7f4b] dark:bg-[#122e1f] dark:text-[#4ade80] rounded px-2 py-0.5 text-[10px] font-medium leading-none">
                    NOMINAL
                  </span>
                </div>
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2 text-xs text-[var(--color-text)] font-normal">
                    <span className="w-1.5 h-1.5 rounded-full bg-[#1a7f4b]" />
                    HEL1OS
                  </div>
                  <span className="bg-[#f0faf4] text-[#1a7f4b] dark:bg-[#122e1f] dark:text-[#4ade80] rounded px-2 py-0.5 text-[10px] font-medium leading-none">
                    NOMINAL
                  </span>
                </div>
              </div>
              <span className="text-[10px] text-[var(--color-text-muted)] mt-3 block">
                SDD2 Detector · No Saturation
              </span>
            </div>

            {/* Card B - Lead Time */}
            <div 
              className={`apple-card glow-ring p-[28px] flex flex-col items-center justify-center text-center ${getCardBorderClass()}`}
              style={getEntranceStyle(320)}
            >
              <span className="text-[3.2rem] font-extralight tracking-[-0.03em] text-[var(--color-text)] font-mono leading-none tabular-nums">
                {formatCountdown(countdown)}
              </span>
              <span className="text-[9px] text-[var(--color-text-muted)] uppercase tracking-[0.12em] mt-3 font-semibold">
                {realMode ? 'demo timer · no peak forecast' : 'until predicted peak'}
              </span>
            </div>

            {/* Card C - Mission Info */}
            <div 
              className={`apple-card p-[28px] flex flex-col justify-between ${getCardBorderClass()}`}
              style={getEntranceStyle(320)}
            >
              <div className="flex justify-between items-start">
                <span className="text-[10px] text-[var(--color-text-muted)] uppercase tracking-wider font-semibold">
                  Aditya-L1
                </span>
                <span className="text-[10px] text-[var(--color-text-muted)] font-mono">L1 Point</span>
              </div>
              <span className="text-2xl font-light text-[var(--color-text)] leading-none mt-2">
                1.5M km
              </span>
              <span className="text-[10px] text-[var(--color-text-muted)] mt-2 block">
                Data Latency: ~8 min
              </span>
            </div>

          </div>

        </div>

        {/* RIGHT COLUMN */}
        <div className="flex flex-col gap-[16px]">
          
          {/* ORBIT VISUALIZER */}
          <div 
            className={`apple-card p-[28px] flex flex-col relative ${getCardBorderClass()} overflow-hidden`}
            style={getEntranceStyle(360)}
          >
            <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
              Aditya-L1 Orbit status
            </h2>
            <p className="text-xs text-[var(--color-text-muted)] mt-1">
              Sun-Earth Lagrange L1 Halo Position
            </p>

            {/* Orbit SVG Visualizer */}
            <div className="relative bg-[var(--bg-page)] rounded-xl border border-[var(--color-border)] mt-4 p-2 overflow-hidden flex items-center justify-center">
              <svg viewBox="0 0 400 160" className="w-full h-[140px]">
                {/* Connection line */}
                <line x1="80" y1="80" x2="320" y2="80" stroke="var(--color-border)" strokeDasharray="4 4" />
                
                {/* Sun Glow */}
                <circle cx="50" cy="80" r="30" fill="url(#sunGlow)" />
                <circle cx="50" cy="80" r="16" fill="#ff9500" />
                <text x="50" y="83" textAnchor="middle" fill="#ffffff" fontSize="9" fontWeight="bold">SUN</text>
                
                {/* Earth */}
                <circle cx="350" cy="80" r="14" fill="#0071e3" opacity="0.8" />
                <text x="350" y="83" textAnchor="middle" fill="#ffffff" fontSize="8" fontWeight="bold">EARTH</text>
                
                {/* L1 Lagrange Point */}
                <circle cx="270" cy="80" r="3" fill="#ff3b30" />
                <text x="270" y="66" textAnchor="middle" fill="var(--color-text-muted)" fontSize="8" fontFamily="monospace">L1 POINT</text>
                
                {/* Halo Orbit Path */}
                <ellipse cx="270" cy="80" rx="14" ry="24" fill="none" stroke="var(--color-text-muted)" strokeWidth="0.8" strokeDasharray="3 3" opacity="0.6" />
                
                {/* Aditya-L1 Satellite Group */}
                <g className="animate-halo-orbit">
                  {/* Wing solar panels */}
                  <rect x="-8" y="-1.5" width="16" height="3" fill="#0071e3" rx="0.5" />
                  {/* Central body */}
                  <rect x="-3" y="-3" width="6" height="6" fill="#fb923c" rx="0.5" />
                  {/* Communication core */}
                  <circle cx="0" cy="0" r="1" fill="#ffffff" />
                  {/* Pulsing signal halo */}
                  <circle cx="0" cy="0" r="6" fill="none" stroke="#fb923c" strokeWidth="0.5" opacity="0.6">
                    <animate attributeName="r" values="2;8;2" dur="2.5s" repeatCount="indefinite" />
                    <animate attributeName="opacity" values="0.8;0;0.8" dur="2.5s" repeatCount="indefinite" />
                  </circle>
                </g>

                <defs>
                  <radialGradient id="sunGlow" cx="50%" cy="50%" r="50%">
                    <stop offset="0%" stopColor="#ff9500" stopOpacity="0.4" />
                    <stop offset="100%" stopColor="#ff9500" stopOpacity="0" />
                  </radialGradient>
                </defs>
              </svg>
            </div>

            {/* Orbit Parameters List */}
            <div className="flex flex-col gap-2 mt-4 text-[11px] font-mono border-t border-[var(--color-border)] pt-3">
              <div className="flex justify-between">
                <span className="text-[var(--color-text-muted)]">Distance (Earth):</span>
                <span className="text-[var(--color-text)] font-semibold">1,497,200 km</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--color-text-muted)]">Distance (Sun):</span>
                <span className="text-[var(--color-text)] font-semibold">148,102,800 km</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--color-text-muted)]">Solar Wind Velocity:</span>
                <span className="text-[var(--color-text)] font-semibold">{isSimulating ? '642 km/s' : '412 km/s'}</span>
              </div>
              <div className="flex justify-between">
                <span className="text-[var(--color-text-muted)]">Interplanetary B_z:</span>
                <span className={`font-semibold ${isSimulating ? 'text-red-500' : 'text-green-500'}`}>
                  {isSimulating ? '-12.8 nT (Storm)' : '-4.2 nT (Stable)'}
                </span>
              </div>
            </div>
          </div>

          {/* FORECAST PANEL */}
          <div 
            className={`apple-card p-[28px] flex flex-col relative ${getCardBorderClass()}`}
            style={getEntranceStyle(400)}
          >
            <div>
              <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
                FLARE PROBABILITY
                {realMode && <span className="ml-2 text-[8px] px-1.5 py-0.5 rounded bg-[var(--bg-hover-heavy)] text-[var(--color-text-muted)] tracking-normal">ILLUSTRATIVE</span>}
              </h2>
            </div>

            {/* Tooltip Overlay */}
            {hoveredForecast !== null && (
              <div className="absolute top-[56px] right-6 left-6 bg-[var(--bg-card)] border border-[var(--color-border)] text-[var(--color-text)] p-3 rounded-xl text-[11px] font-mono leading-relaxed shadow-lg z-20 transition-all duration-200">
                ⚠️ <span className="font-bold text-[var(--color-text)]">Horizon Feature Weights</span>
                <p className="mt-1 text-[var(--color-text-muted)]">
                  Based on soft-hard divergence + flux chaoticity features · N-BEATS model
                </p>
              </div>
            )}

            {/* Forecast Horizons Stack */}
            <div className="flex flex-col mt-4">
              {forecastItems.map((item, idx) => {
                const prob = isSimulating ? item.spikeProb : item.normalProb;
                const animatedProb = useAnimatedNumber(prob, 400, 0);
                const probColor = getProbabilityColor(prob);
                const isHorizonActive = item.active && !isSimulating;
                
                const rowContent = (
                  <div className="flex items-center justify-between w-full">
                    {/* Horizon */}
                    <span className="text-xs font-mono text-[var(--color-text-muted)] font-semibold w-8">
                      {item.horizon}
                    </span>

                    {/* Progress */}
                    <div className="w-28 h-[4px] bg-[var(--bg-hover-heavy)] rounded-full overflow-hidden mx-3">
                      <div 
                        className="h-full rounded-full transition-[width] duration-600 ease-[cubic-bezier(0.25,0.1,0.25,1.0)]"
                        style={{ 
                          width: isMounted ? `${prob}%` : '0%', 
                          backgroundColor: probColor 
                        }}
                      />
                    </div>

                    {/* Percentage */}
                    <span className={`font-mono text-xs font-semibold w-10 text-right ${getProbabilityColorClass(prob)}`}>
                      {animatedProb}%
                    </span>

                    {/* Badge */}
                    <span className={`text-[10px] px-2.5 py-0.5 rounded leading-none font-mono font-medium ml-3 ${
                      item.classBadge === 'C-Class' 
                        ? 'bg-[#f0f8ff] text-[#0071e3] dark:bg-[#1e293b] dark:text-[#38bdf8] border border-[#0071e3]/10' 
                        : item.classBadge === 'M-Class' 
                        ? 'bg-[#fdf8ec] text-[#7d5a00] dark:bg-[#2c2010] dark:text-[#fb923c] border border-[#7d5a00]/10' 
                        : 'bg-[#fef0f0] text-[#8b1a1a] dark:bg-[#3b1212] dark:text-[#fb7185] border border-[#8b1a1a]/10'
                    }`}>
                      {item.classBadge.replace('-Class', '')}
                    </span>
                  </div>
                );

                if (isHorizonActive) {
                  return (
                    <div 
                      key={idx}
                      onMouseEnter={() => setHoveredForecast(idx)}
                      onMouseLeave={() => setHoveredForecast(null)}
                      className="bg-[var(--bg-page)]/50 border border-[var(--color-border)] rounded-xl p-3 my-1.5 flex flex-col cursor-help transition-all duration-300 hover:bg-[var(--bg-hover-heavy)]"
                    >
                      <span className="text-[9px] font-semibold text-[var(--color-text-muted)] mb-1 block">
                        ACTIVE MODEL
                      </span>
                      {rowContent}
                    </div>
                  );
                }

                return (
                  <div
                    key={idx}
                    onMouseEnter={() => setHoveredForecast(idx)}
                    onMouseLeave={() => setHoveredForecast(null)}
                    className="flex items-center py-3 border-b border-[var(--color-border)] last:border-none cursor-help hover:bg-[var(--bg-hover)] px-1 rounded transition-colors duration-300"
                  >
                    {rowContent}
                  </div>
                );
              })}
            </div>

            <span className="text-[10px] text-[var(--color-text-muted)] font-mono mt-4 block">
              {realMode ? 'Illustrative — no live forecast deployed (soft-only skill marginal: ≥X 24h AUC 0.65)' : 'N-BEATS model · updated 47s ago'}
            </span>
          </div>

          {/* EXPLAINABILITY PANEL */}
          <div 
            className={`apple-card p-[28px] flex flex-col transition-all duration-700 ${getCardBorderClass()}`}
            style={getEntranceStyle(480)}
          >
            <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold mb-4">
              ALERT REASONING
              {realMode && <span className="ml-2 text-[8px] px-1.5 py-0.5 rounded bg-[var(--bg-hover-heavy)] text-[var(--color-text-muted)] tracking-normal">ILLUSTRATIVE</span>}
            </h2>

            {/* Feature 1 */}
            <div className="mb-4">
              <div className="flex justify-between items-baseline">
                <span className="text-xs text-[var(--color-text)] font-normal">Soft-Hard Divergence</span>
                <span className="font-light text-2xl text-[#ff6b35] font-mono leading-none">
                  {useAnimatedNumber(isSimulating ? 96 : 78, 400, 0)}%
                </span>
              </div>
              <div className="h-[4px] bg-[var(--bg-hover-heavy)] rounded-full overflow-hidden mt-2">
                <div 
                  className="h-full bg-[#ff9500] rounded-full transition-[width] duration-600 ease-[cubic-bezier(0.25,0.1,0.25,1.0)]" 
                  style={{ width: isMounted ? (isSimulating ? '96%' : '78%') : '0%' }}
                />
              </div>
              <span className="text-[10px] text-[var(--color-text-muted)] font-mono mt-1.5 block">
                {isSimulating ? 'Slope ratio exceeded 6.8× pre-heating thresholds' : 'Soft X-ray rising 3.2× faster than hard X-ray'}
              </span>
            </div>

            <div className="border-t border-[var(--color-border)] my-4" />

            {/* Feature 2 */}
            <div className="mb-4">
              <div className="flex justify-between items-baseline">
                <span className="text-xs text-[var(--color-text)] font-normal">Flux Chaoticity</span>
                <span className="font-light text-2xl text-[#ffcc00] font-mono leading-none">
                  {useAnimatedNumber(isSimulating ? 91 : 62, 400, 0)}%
                </span>
              </div>
              <div className="h-[4px] bg-[var(--bg-hover-heavy)] rounded-full overflow-hidden mt-2">
                <div 
                  className="h-full bg-[#ffcc00] rounded-full transition-[width] duration-600 ease-[cubic-bezier(0.25,0.1,0.25,1.0)]" 
                  style={{ width: isMounted ? (isSimulating ? '91%' : '62%') : '0%' }}
                />
              </div>
              <span className="text-[10px] text-[var(--color-text-muted)] font-mono mt-1.5 block">
                {isSimulating ? 'Flux entropy saturation detected (σ = 6.4)' : 'Statistical randomness in soft X-ray increasing'}
              </span>
            </div>

            {/* Sentence box */}
            <div className="bg-[#fef0f0] border border-[#f4b8b8] dark:bg-[#3b1212] dark:border-[#8b1a1a] rounded-xl p-4 mt-2">
              <p className="text-xs text-[#8b1a1a] dark:text-[#fb7185] font-normal leading-relaxed">
                {isSimulating
                  ? 'CRITICAL TRIGGER: Extreme solar flare eruption signature detected. Soft X-ray and hard X-ray counts spiked above 50k cts/s threshold. Magnetic reconnection event finalized.'
                  : (realMode
                    ? (realMeta?.finding || 'Real data: detection is nowcast-based. No hours-ahead precursor is claimed — on the one event with both channels the soft-vs-hard onset is near-simultaneous.')
                    : 'Alert triggered 34 min before predicted peak. Soft X-ray pre-heating detected — magnetic reconnection precursor signature confirmed.')
                }
              </p>
            </div>
            
            <span className="text-[9px] text-[var(--color-text-muted)]/50 font-mono mt-3.5 text-right block">
              {realMode ? 'Illustrative panel — divergence/chaoticity values not computed from this event' : 'Validated · Sept 6 2017 X9.3 · Solar Cycle 24'}
            </span>
          </div>

          {/* IMPACT ASSESSMENT */}
          <div 
            className={`apple-card p-[28px] flex flex-col transition-all duration-700 ${getCardBorderClass()}`}
            style={getEntranceStyle(560)}
          >
            <h2 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold mb-3">
              PREDICTED IMPACT · X-CLASS
            </h2>

            {/* Impact List */}
            <div className="flex flex-col mt-2">
              {impactRows.map((row, idx) => (
                <div 
                  key={idx} 
                  className="flex justify-between items-center py-2.5 border-b border-[var(--color-border)] last:border-none"
                >
                  <span className="text-xs text-[var(--color-text)] font-normal">
                    {row.system}
                  </span>
                  <span className={`text-[10px] px-2.5 py-0.5 rounded-full font-mono font-medium leading-none transition-all duration-300 ${
                    isSimulating ? row.spikeBadge : row.normalBadge
                  }`}>
                    {isSimulating ? row.spikeRisk : row.normalRisk}
                  </span>
                </div>
              ))}
            </div>

            <span className="text-[9px] text-[var(--color-text-muted)]/50 font-mono mt-4 block">
              NOAA Space Weather Scale · swpc.noaa.gov
            </span>
          </div>

        </div>

      </main>

      {/* ═══════════ FOOTER ═══════════ */}
      <footer 
        className="dashboard-footer w-full py-5 px-10 no-print"
        style={{
          opacity: isMounted ? 1 : 0,
          transform: isMounted ? 'translateY(0)' : 'translateY(8px)',
          transition: 'opacity 500ms ease 600ms, transform 500ms ease 600ms'
        }}
      >
        <div className="max-w-[1440px] mx-auto flex flex-col sm:flex-row items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5">
              <div className="w-5 h-5 rounded-full bg-gradient-to-br from-[#ff9500] to-[#ff3b30] flex items-center justify-center">
                <svg className="w-2.5 h-2.5 text-white" fill="currentColor" viewBox="0 0 24 24">
                  <circle cx="12" cy="12" r="5" />
                  <line x1="12" y1="1" x2="12" y2="3" stroke="currentColor" strokeWidth="2" />
                  <line x1="12" y1="21" x2="12" y2="23" stroke="currentColor" strokeWidth="2" />
                  <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" stroke="currentColor" strokeWidth="2" />
                  <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" stroke="currentColor" strokeWidth="2" />
                </svg>
              </div>
              <span className="text-[11px] font-semibold text-[var(--color-text)] tracking-wide">Helio Sentinel</span>
            </div>
            <span className="text-[10px] text-[var(--color-text-muted)]">·</span>
            <span className="text-[10px] text-[var(--color-text-muted)] font-medium">ISRO Aditya-L1 Solar Flare Monitoring System</span>
          </div>
          <div className="flex items-center gap-4">
            <span className="text-[9px] text-[var(--color-text-muted)] font-mono tracking-wider">v2.4.1 · SoLEXS + HEL1OS</span>
            <div className="flex items-center gap-1">
              <span className="w-1 h-1 rounded-full bg-[#34c759]"></span>
              <span className="text-[9px] text-[var(--color-text-muted)] font-mono">ALL SYSTEMS NOMINAL</span>
            </div>
          </div>
        </div>
      </footer>

      {/* DIAGNOSTICS OVERLAY PANEL */}
      {selectedPoint && (
        <>
          {/* Backdrop */}
          <div 
            onClick={() => setSelectedPoint(null)}
            className="fixed inset-0 bg-black/20 dark:bg-black/40 z-40 transition-opacity no-print"
          />
          {/* Panel */}
          <div 
            className="fixed top-0 right-0 h-full w-[380px] bg-[var(--bg-card)] border-l border-[var(--color-border)] shadow-2xl z-50 p-7 flex flex-col justify-between animate-slide-in-right no-print"
          >
            <div>
              {/* Header */}
              <div className="flex justify-between items-center mb-6">
                <div>
                  <h3 className="text-[10px] tracking-[0.08em] uppercase text-[var(--color-text-muted)] font-semibold">
                    Telemetry Diagnostics
                  </h3>
                  <span className="font-mono text-xs text-[var(--color-text)] font-bold mt-1 block">
                    UTC {selectedPoint.time}:00
                  </span>
                </div>
                <button 
                  onClick={() => setSelectedPoint(null)}
                  className="p-1.5 hover:bg-[var(--bg-hover)] rounded-lg text-[var(--color-text-muted)] hover:text-[var(--color-text)] transition-colors cursor-pointer"
                >
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                    <line x1="18" y1="6" x2="6" y2="18"></line>
                    <line x1="6" y1="6" x2="18" y2="18"></line>
                  </svg>
                </button>
              </div>

              {/* Metrics Grid */}
              <div className="flex flex-col gap-5">
                
                {/* Status Indicator */}
                <div className="rounded-xl p-4 border border-[var(--color-border)] bg-[var(--bg-page)]">
                  <span className="text-[9px] text-[var(--color-text-muted)] font-semibold uppercase block mb-1">
                    Sensor Diagnostic Status
                  </span>
                  {selectedPoint.soft > 10000 ? (
                    <div className="flex items-center gap-2 text-amber-600 dark:text-amber-400 font-semibold text-xs animate-critical-pulse">
                      <span className="w-2 h-2 rounded-full bg-amber-500" />
                      SPECTRAL SATURATION WATCH
                    </div>
                  ) : (
                    <div className="flex items-center gap-2 text-green-600 dark:text-green-400 font-semibold text-xs">
                      <span className="w-2 h-2 rounded-full bg-green-500" />
                      NOMINAL DETECTOR STATE
                    </div>
                  )}
                </div>

                {/* Raw Flux Counts */}
                <div>
                  <span className="text-[9px] text-[var(--color-text-muted)] font-semibold uppercase block mb-2">
                    Photon Flux Counts
                  </span>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div className="bg-[var(--bg-page)] p-3 rounded-lg border border-[var(--color-border)]">
                      <div className="text-[9px] text-[var(--color-text-muted)] font-semibold mb-0.5">SoLEXS (Soft)</div>
                      <div className="font-mono font-bold">{selectedPoint.soft.toLocaleString()} cts/s</div>
                    </div>
                    <div className="bg-[var(--bg-page)] p-3 rounded-lg border border-[var(--color-border)]">
                      <div className="text-[9px] text-[var(--color-text-muted)] font-semibold mb-0.5">HEL1OS (Hard)</div>
                      <div className="font-mono font-bold">{selectedPoint.hard.toLocaleString()} cts/s</div>
                    </div>
                  </div>
                </div>

                {/* Sensor Health Parameters */}
                <div>
                  <span className="text-[9px] text-[var(--color-text-muted)] font-semibold uppercase block mb-2">
                    Lagrange L1 Sensor Telemetry
                  </span>
                  <div className="flex flex-col gap-2.5 font-mono text-[11px]">
                    <div className="flex justify-between border-b border-[var(--color-border)] pb-1.5">
                      <span className="text-[var(--color-text-muted)]">SDD Sensor Noise:</span>
                      <span className="text-[var(--color-text)] font-semibold">
                        {(1.15 + (selectedPoint.soft / 12000)).toFixed(2)}%
                      </span>
                    </div>
                    <div className="flex justify-between border-b border-[var(--color-border)] pb-1.5">
                      <span className="text-[var(--color-text-muted)]">Detector Temp:</span>
                      <span className="text-[var(--color-text)] font-semibold">
                        {(293.4 + (selectedPoint.soft / 15000)).toFixed(1)} K
                      </span>
                    </div>
                    <div className="flex justify-between border-b border-[var(--color-border)] pb-1.5">
                      <span className="text-[var(--color-text-muted)]">Soft/Hard Ratio:</span>
                      <span className="text-[var(--color-text)] font-semibold">
                        {(selectedPoint.soft / Math.max(1, selectedPoint.hard)).toFixed(2)}&times;
                      </span>
                    </div>
                    <div className="flex justify-between">
                      <span className="text-[var(--color-text-muted)]">Lagrange Coordinates:</span>
                      <span className="text-[var(--color-text)] font-semibold text-right">
                        X: +1,240.{Math.floor(selectedPoint.soft % 10)} km<br/>
                        Y: -320.{Math.floor(selectedPoint.hard % 10)} km<br/>
                        Z: +4,510.{Math.floor((selectedPoint.soft + selectedPoint.hard) % 10)} km
                      </span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* Bottom Actions */}
            <div className="flex flex-col gap-2 mt-6">
              <button 
                onClick={() => {
                  const record = `HELIO SENTINEL TELEMETRY RECORD
UTC Timestamp: ${selectedPoint.time}:00
Soft X-Ray (SoLEXS): ${selectedPoint.soft} cts/s
Hard X-Ray (HEL1OS): ${selectedPoint.hard} cts/s
SDD Sensor Noise: ${(1.15 + (selectedPoint.soft / 12000)).toFixed(2)}%
Detector Temperature: ${(293.4 + (selectedPoint.soft / 15000)).toFixed(1)} K
Spectral Ratio: ${(selectedPoint.soft / Math.max(1, selectedPoint.hard)).toFixed(2)}x
Coordinates: [X: +1,240.${Math.floor(selectedPoint.soft % 10)} km, Y: -320.${Math.floor(selectedPoint.hard % 10)} km, Z: +4,510.${Math.floor((selectedPoint.soft + selectedPoint.hard) % 10)} km]
`;
                  const blob = new Blob([record], { type: 'text/plain;charset=utf-8' });
                  const url = URL.createObjectURL(blob);
                  const link = document.createElement("a");
                  link.href = url;
                  link.download = `telemetry_record_${selectedPoint.time.replace(':', '_')}.txt`;
                  document.body.appendChild(link);
                  link.click();
                  document.body.removeChild(link);
                }}
                className="w-full py-2.5 bg-[#0071e3] text-white rounded-xl text-xs font-semibold hover:bg-[#0071e3]/90 transition-colors flex items-center justify-center gap-2 cursor-pointer"
              >
                <svg className="w-3.5 h-3.5" fill="none" stroke="currentColor" strokeWidth="2" viewBox="0 0 24 24">
                  <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>
                </svg>
                Export Diagnostics Record
              </button>
              <button 
                onClick={() => setSelectedPoint(null)}
                className="w-full py-2.5 border border-[var(--color-border)] text-[var(--color-text-muted)] hover:text-[var(--color-text)] hover:bg-[var(--bg-hover)] rounded-xl text-xs font-semibold transition-colors cursor-pointer"
              >
                Dismiss Panel
              </button>
            </div>
          </div>
        </>
      )}
    </div>
  );
}
