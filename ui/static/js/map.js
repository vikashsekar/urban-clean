document.addEventListener("DOMContentLoaded", function () {
  const svg = document.getElementById("map-svg");
  const container = document.getElementById("map-container") || document.getElementById("mini-map");
  const detailPanel = document.getElementById("location-details");
  // Create a group for applying zoom/pan transforms
  const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
  g.setAttribute("id", "map-layer");
  // Move any existing children into the group
  while (svg.firstChild) { g.appendChild(svg.firstChild); }
  svg.appendChild(g);
  let scale = 1;
  let translate = { x: 0, y: 0 };
  let isPanning = false;
  let start = { x: 0, y: 0 };
  // Zoom with mouse wheel
  svg.addEventListener('wheel', (e) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? -0.1 : 0.1;
    const newScale = Math.min(Math.max(0.5, scale + delta), 3);
    const rect = svg.getBoundingClientRect();
    const cx = e.clientX - rect.left;
    const cy = e.clientY - rect.top;
    translate.x = cx - (cx - translate.x) * (newScale / scale);
    translate.y = cy - (cy - translate.y) * (newScale / scale);
    scale = newScale;
    updateTransform();
  }, { passive: false });
  // Pan with mouse drag
  svg.addEventListener('mousedown', (e) => {
    isPanning = true;
    start.x = e.clientX - translate.x;
    start.y = e.clientY - translate.y;
    e.preventDefault();
    svg.style.cursor = 'grabbing';
  });
  svg.addEventListener('mousemove', (e) => {
    if (!isPanning) return;
    translate.x = e.clientX - start.x;
    translate.y = e.clientY - start.y;
    updateTransform();
  });
  svg.addEventListener('mouseup', () => {
    isPanning = false;
    svg.style.cursor = 'grab';
  });
  svg.addEventListener('mouseleave', () => {
    isPanning = false;
    svg.style.cursor = 'grab';
  });
  function updateTransform() { g.setAttribute('transform', `translate(${translate.x},${translate.y}) scale(${scale})`); }

  
  let mapData = { nodes: [], edges: [] };
  let dynamicNodes = [];
  let activeLayers = { bins: true, trucks: true, plants: true };
  let bounds = { minLat: Infinity, maxLat: -Infinity, minLon: Infinity, maxLon: -Infinity };

  // Generate bounds from initial static map data to stop jitter
  async function initMap() {
    try {
      const res = await fetch("/api/map-data");
      mapData = await res.json();
      
      mapData.nodes.forEach(n => {
        bounds.minLat = Math.min(bounds.minLat, n.lat);
        bounds.maxLat = Math.max(bounds.maxLat, n.lat);
        bounds.minLon = Math.min(bounds.minLon, n.lon);
        bounds.maxLon = Math.max(bounds.maxLon, n.lon);
      });
      
      const latP = (bounds.maxLat - bounds.minLat) * 0.15 || 0.01;
      const lonP = (bounds.maxLon - bounds.minLon) * 0.15 || 0.01;
      bounds.minLat -= latP; bounds.maxLat += latP;
      bounds.minLon -= lonP; bounds.maxLon += lonP;

      setInterval(pollDynamcs, 1000);
      pollDynamcs();
    } catch(e) { console.error(e); }
  }

  async function pollDynamcs() {
    try {
      const [binsRes, trucksRes, plantsRes] = await Promise.all([
        fetch('/api/bins-stats'),
        fetch('/api/vehicles-stats'),
        fetch('/api/plants-stats')
      ]);
      const bins = await binsRes.json();
      const trucks = await trucksRes.json();
      const plants = await plantsRes.json();

      const locDict = {};
      mapData.nodes.forEach(n => locDict[n.id] = n);

      dynamicNodes = [];
      
      bins.forEach(b => {
        let loc = locDict[b.location_id];
        let fill = '#28a745'; // Green (Empty/Low)
        if (b.current_percentage > 75) fill = '#dc3545'; // Red (Full)
        else if (b.current_percentage >= 40) fill = '#ffc107'; // Yellow (Filling)
        
        if(loc) dynamicNodes.push({
          id: b.id, type: 'bin', lat: loc.lat, lon: loc.lon, name: `${loc.name} (${b.current_percentage.toFixed(0)}%)`, area: loc.name, obj: b, color: fill, icon: '\uf1b8' // fa-recycle
        });
      });

      trucks.forEach(t => {
        dynamicNodes.push({id: t.id, type: 'truck', lat: t.lat, lon: t.lon, name: t.id, obj: t, color: '#3b82f6', icon: '\uf4df'}); // fa-truck-moving
      });

      plants.segregation.concat(plants.processing).forEach(p => {
        let isSeg = p.id && p.id.includes('seg');
        dynamicNodes.push({id: p.id, type: 'plant', lat: p.lat, lon: p.lon, name: p.name, obj: p, color: isSeg ? '#f59e0b' : '#8b5cf6', icon: '\uf275'}); // fa-industry
      });

      render();
    } catch(e) { console.error(e); }
  }

  function render() {
    const w = container.clientWidth, h = container.clientHeight;
    const sLat = l => h - ((l - bounds.minLat) / (bounds.maxLat - bounds.minLat)) * h;
    const sLon = l => ((l - bounds.minLon) / (bounds.maxLon - bounds.minLon)) * w;

    // 1. Render Static Edges (only if they aren't already rendered)
    let staticEdgesGroup = g.querySelector('#static-edges');
    if (!staticEdgesGroup) {
      staticEdgesGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
      staticEdgesGroup.setAttribute("id", "static-edges");
      g.appendChild(staticEdgesGroup);
      
      mapData.edges.forEach(e => {
        const src = mapData.nodes.find(n => n.id === e.source);
        const tgt = mapData.nodes.find(n => n.id === e.target);
        if(src && tgt) {
          let line = document.createElementNS("http://www.w3.org/2000/svg", "line");
          line.setAttribute("x1", sLon(src.lon)); line.setAttribute("y1", sLat(src.lat));
          line.setAttribute("x2", sLon(tgt.lon)); line.setAttribute("y2", sLat(tgt.lat));
          line.classList.add('edge');
          staticEdgesGroup.appendChild(line);
        }
      });
    }

    // 2. Render Active Truck Routes (Polylines)
    let routesGroup = g.querySelector('#truck-routes');
    if (routesGroup) {
      routesGroup.innerHTML = "";
    } else {
      routesGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
      routesGroup.setAttribute("id", "truck-routes");
      g.appendChild(routesGroup);
    }

    dynamicNodes.filter(n => n.type === 'truck' && n.obj.status === 'en-route' && n.obj.path_coords && n.obj.path_coords.length > 0).forEach(t => {
      let polyline = document.createElementNS("http://www.w3.org/2000/svg", "polyline");
      let points = `${sLon(t.lon)},${sLat(t.lat)} `;
      t.obj.path_coords.forEach(p => {
          points += `${sLon(p.lon)},${sLat(p.lat)} `;
      });
      polyline.setAttribute("points", points.trim());
      polyline.classList.add('edge');
      polyline.style.stroke = t.color;
      polyline.style.strokeOpacity = 0.8;
      polyline.style.strokeWidth = 2.5;
      polyline.style.strokeDasharray = '6 4';
      polyline.style.fill = 'none';
      polyline.style.animation = 'flow 2s linear infinite';
      routesGroup.appendChild(polyline);
    });

    // 3. Render/Update Dynamic Nodes
    let nodesGroup = g.querySelector('#nodes-group');
    if (!nodesGroup) {
      nodesGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
      nodesGroup.setAttribute("id", "nodes-group");
      g.appendChild(nodesGroup);
    }

    const currentIds = new Set();
    
    dynamicNodes.filter(n => activeLayers[n.type + 's']).forEach(n => {
      const elementId = `node-${n.id.replace(/[^a-zA-Z0-9_-]/g, '_')}`;
      currentIds.add(elementId);
      
      let nodeEl = nodesGroup.querySelector(`#${elementId}`);
      if (nodeEl) {
        // Update position and color
        nodeEl.setAttribute('transform', `translate(${sLon(n.lon)}, ${sLat(n.lat)})`);
        
        let circleGlow = nodeEl.querySelector('.circle-glow');
        if (circleGlow) circleGlow.setAttribute("fill", n.color);
        
        let circle = nodeEl.querySelector('.main-circle');
        if (circle) circle.setAttribute("stroke", n.color);
        
        let iconText = nodeEl.querySelector('.icon-text');
        if (iconText) iconText.setAttribute('fill', n.color);
        
        let labelText = nodeEl.querySelector('.node-label');
        if (labelText) labelText.textContent = n.name.length > 15 ? n.name.substring(0, 15) + '...' : n.name;
        
        // Update stored reference and click listener
        nodeEl.onclick = () => showDetails(n);
      } else {
        // Create new node group
        nodeEl = document.createElementNS("http://www.w3.org/2000/svg", "g");
        nodeEl.setAttribute('id', elementId);
        nodeEl.classList.add('node');
        nodeEl.classList.add('node-group');
        nodeEl.style.transition = 'transform 0.8s cubic-bezier(0.25, 0.8, 0.25, 1)';
        nodeEl.setAttribute('transform', `translate(${sLon(n.lon)}, ${sLat(n.lat)})`);
        
        // Glow background
        let circleGlow = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        circleGlow.classList.add('circle-glow');
        circleGlow.setAttribute("r", n.type === 'plant' ? "18" : "14");
        circleGlow.setAttribute("fill", n.color);
        circleGlow.setAttribute("opacity", "0.2");
        circleGlow.style.filter = "blur(4px)";
        nodeEl.appendChild(circleGlow);
        
        // Node circle
        let circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
        circle.classList.add('main-circle');
        circle.setAttribute("r", n.type === 'plant' ? "14" : "10");
        circle.setAttribute("fill", "#1e293b"); // Slate 800
        circle.setAttribute("stroke", n.color);
        circle.setAttribute("stroke-width", "2");
        nodeEl.appendChild(circle);

        // Icon (FontAwesome via text element)
        let text = document.createElementNS("http://www.w3.org/2000/svg", "text");
        text.classList.add('icon-text');
        text.textContent = n.icon;
        text.setAttribute('font-family', '"Font Awesome 6 Free"');
        text.setAttribute('font-weight', '900');
        text.setAttribute('font-size', n.type === 'plant' ? '12' : '10');
        text.setAttribute('fill', n.color);
        text.setAttribute('text-anchor', 'middle');
        text.setAttribute('dominant-baseline', 'central');
        text.setAttribute('y', '1');
        nodeEl.appendChild(text);

        // Label background
        let labelBg = document.createElementNS("http://www.w3.org/2000/svg", "rect");
        labelBg.setAttribute('x', '-50');
        labelBg.setAttribute('y', '18');
        labelBg.setAttribute('width', '100');
        labelBg.setAttribute('height', '18');
        labelBg.setAttribute('rx', '4');
        labelBg.classList.add('node-label-bg');
        nodeEl.appendChild(labelBg);

        // Label
        let label = document.createElementNS("http://www.w3.org/2000/svg", "text");
        label.classList.add('node-label');
        label.textContent = n.name.length > 15 ? n.name.substring(0, 15) + '...' : n.name;
        label.setAttribute('y', '30');
        label.setAttribute('text-anchor', 'middle');
        nodeEl.appendChild(label);

        nodeEl.addEventListener('click', () => showDetails(n));
        nodesGroup.appendChild(nodeEl);
      }
    });

    // Remove nodes that are no longer active
    Array.from(nodesGroup.children).forEach(child => {
      if (!currentIds.has(child.getAttribute('id'))) {
        nodesGroup.removeChild(child);
      }
    });
  }

  function showDetails(node) {
      if (!detailPanel) return;
      document.getElementById("detail-name").textContent = node.area || node.name;
      document.getElementById("detail-type").textContent = `Type: ${node.type.toUpperCase()}`;
      let level = 100;
      if (node.type === 'bin') level = node.obj.current_percentage || 0;
      if (node.type === 'truck') level = ((node.obj.max_capacity - (node.obj.available_capacity || node.obj.max_capacity)) / node.obj.max_capacity) * 100;
      if (node.type === 'plant') level = ((node.obj.max_capacity - (node.obj.available_capacity || node.obj.max_capacity)) / node.obj.max_capacity) * 100;
      
      // Update styling based on severity
      const progressFill = document.getElementById("detail-progress");
      if (level > 80) progressFill.style.background = 'var(--danger)';
      else if (level > 50) progressFill.style.background = 'var(--accent)';
      else progressFill.style.background = 'var(--primary)';

      document.getElementById("detail-level").textContent = `${level.toFixed(1)}% Usage`;
      progressFill.style.width = `${level.toFixed(1)}%`;
      detailPanel.style.display = "block";
  }

  window.toggleLayer = function(layer) {
    if(activeLayers.hasOwnProperty(layer)) { activeLayers[layer] = !activeLayers[layer]; render(); }
  };
  
  initMap();
});
