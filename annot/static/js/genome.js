const maxChromosomeSize = 4641652; // Longueur totale du chromosome 
console.log(selectedGeneData);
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
    .domain([windowStart, windowStart+visibleRange]) // Domaine initial
    .range([0, width]);


tooltip.style("display", "block").style("opacity", 0.9);
// Dessiner les gènes
function drawGenes() {
    svg.selectAll(".gene").remove(); // Supprimer les gènes existants
    svg.selectAll(".base").remove();

    const visibleSeq = chromsequence.slice(windowStart, windowStart + visibleRange);
    svg.selectAll(".base")
        .data(visibleSeq.split('').map((base, index) => [index + windowStart, base])) // Index global de la base
        .enter()
        .append("text")
        .attr("class", "base")
        .attr("x", d => xScale(d[0])) // Position horizontale en pixels
        .attr("y", 120) // Position en dessous des rectangles
        .text(d => d[1]) // Texte de la lettre
        .attr("fill", d => {
            // Colorer les bases correspondant à un gène
            const gene = selectedGeneData.find(g => g[1] <= d[0] && g[2] >= d[0]);
            return gene ? "red" : "black"; // Rouge pour les bases dans un gène
        })
        .on("mouseover", (event, d) => {
            tooltip.style("display", "block")
                .html(`<strong>Base: ${d[1]}</strong><br>Position: ${d[0]}`)
                .style("left", (event.pageX + 10) + "px")
                .style("top", (event.pageY + 10) + "px");
        })
        .on("mouseout", () => {
            tooltip.style("display", "none");
        });




    // pour dessiner les genes en rectangle sur le chromosome
    svg.selectAll(".gene")
        .data(selectedGeneData.filter(d => d[2] >= windowStart && d[1] <= windowStart + visibleRange)) // Filtrer par fenêtre visible
        .enter()
        .append("rect")
        .attr("class", "gene")
        .attr("x", d => xScale(d[1]))// S'assurer qu'il n'y a pas de positions négatives        
        .attr("y", 50)
        .attr("width", d => Math.max(0, xScale(d[2] - windowStart) - xScale(d[1] - windowStart))) // Eviter une largeur négative        
        .attr("height", 50)
        .on("mouseover", (event, d) => {
            window.geneID = d[0];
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
            const url = `/gene_protein/${geneID}`;
            window.location.href = url;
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
    drawGenes();
    updateXAxis();
});

// Initialiser le graphique
drawGenes();
updateXAxis();
document.getElementById("zoom-value").textContent = `Zoom: ${zoomLevel}x`;
document.getElementById("window-range").max = maxChromosomeSize - visibleRange;
document.getElementById("window-range").value = windowStart;
document.getElementById("zoom-range").value = zoomLevel;
