const maxChromosomeSize = 4641652; // Longueur totale du chromosome 

// Variables globales pour lz zoom et la fnetre
let zoomLevel = 1;
let visibleRange = maxChromosomeSize/zoomLevel;
let windowStart = 0;

const svg = d3.select("svg");
const width = +svg.attr("width");
const height = +svg.attr("height");

const tooltip = d3.select("#tooltip");

// Échelle X pour mapper les positions génomiques aux pixels
const xScale = d3.scaleLinear()
    .domain([0, visibleRange]) // Domaine initial
    .range([0, width]);


tooltip.style("display", "block").style("opacity", 0.9);
// Dessiner les gènes
function drawGenes() {
    // console.log(selectedGeneData.filter(d => d[2] >= windowStart && d[1] <= windowStart + visibleRange))
    svg.selectAll(".gene").remove(); // Supprimer les gènes existants

    svg.selectAll(".gene")
        .data(selectedGeneData.filter(d => d[2] >= windowStart && d[1] <= windowStart + visibleRange)) // Filtrer par fenêtre visible
        .enter()
        .append("rect")
        .attr("class", "gene")
        .attr("x", d => xScale(d[1] - windowStart)) // Ajuster par rapport à la fenêtre
        .attr("y", 50)
        .attr("width", d => xScale(d[2] - d[1]))
        .attr("height", 50)
        .on("mouseover", (event, d) => {
            tooltip.style("display", "block")
                .html(`<strong>${d[0]}</strong><br>Start: ${d[1]}<br>End: ${d[2]}`)
                .style("left", (event.pageX + 10) + "px")
                .style("top", (event.pageY + 10) + "px");
        })
        .on("mousemove", (event) => {
            tooltip.style("left", (event.pageX + 10) + "px")
                .style("top", (event.pageY + 10) + "px");
        })
        .on("mouseout", () => {
            tooltip.style("display", "none");
        })
        .on("click", d => {
            // Redirigez vers une URL spécifique
            window.location.href = `/gene/${d[0]}`;
        });
}
   // Dessiner l'axe X
function updateXAxis() {
    svg.select(".x-axis").remove(); // Supprimer l'axe précédent
    const xAxis = d3.axisBottom(xScale).ticks(10);
    svg.append("g")
        .attr("class", "x-axis")
        .attr("transform", `translate(0, ${height - 50})`)
        .call(xAxis);
}

// Initialisation des sliders
const zoomSlider = document.getElementById("zoom-range");
const windowSlider = document.getElementById("window-range");

// Mettre à jour le zoom
zoomSlider.addEventListener("input", function () {
    zoomLevel = +zoomSlider.value;
    visibleRange = maxChromosomeSize / zoomLevel;

    // Mettre à jour les paramètres de la fenêtre
    windowSlider.max = maxChromosomeSize - visibleRange;
    console.log(visibleRange,windowSlider.max,windowStart, windowStart + visibleRange)
    // Ajuster l'échelle et redessiner
    xScale.domain([windowStart, windowStart + visibleRange]);
    drawGenes();
    updateXAxis();
    document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
});

// Mettre à jour la fenêtre
windowSlider.addEventListener("input", function () {
    windowStart = +windowSlider.value;

    // Ajuster l'échelle et redessiner
    xScale.domain([windowStart, windowStart + visibleRange]);
    console.log(visibleRange,windowSlider.max,windowStart, windowStart + visibleRange)
    drawGenes();
    updateXAxis();
});

// Initialiser le graphique
drawGenes();
updateXAxis();
document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
document.getElementById("window-range").value = windowStart;
document.getElementById("zoom-range").value = zoomLevel;
