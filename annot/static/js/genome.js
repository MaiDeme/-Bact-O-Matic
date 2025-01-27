const svg = d3.select("svg");
const width = +svg.attr("width");
const height = +svg.attr("height");

const maxChromosomeLength = 4641652; // Longueur totale du chromosome (exemple)
let zoomLevel = 1; // Niveau de zoom initial
const minZoom = 1;

const maxZoom = 100;
const windowWidth = 500000; // Taille de la fenêtre visible, par exemple 500,000 bases par vue
const zoomScaleFactor = 10; // Facteur de zoom

let currentWindowStart = 0;

const tooltip = d3.select("#tooltip");


const xScale = d3.scaleLinear()
    .domain([0, maxChromosomeLength])
    .range([0, width]);

// Créer une échelle pour gérer le zoom (afficher plus ou moins de gènes)
const xScaleZoom = d3.scaleLinear()
    .domain([0,100])
    .range([0, width]);


// Appliquer l'événement sur le slider de zoom
document.getElementById("zoom-slider").addEventListener("input", function() {
    currentZoomLevel =this.value;
    document.getElementById("zoom-value").textContent = `Zoom: ${currentZoomLevel}x`;
    updateVisualization();
});

// Appliquer l'événement sur le slider de fenêtre
document.getElementById("window-slider").addEventListener("input", function() {
    currentWindowStart = parseInt(this.value);
    document.getElementById("window-value").textContent = `Fenêtre: ${currentWindowStart}`;
    updateVisualization();
});

function updateScaleDisplay() {
    const scaleDisplay = document.getElementById("scale-display");
    scaleDisplay.textContent = `Scale: Domain - ${xScale.domain()} | Range - ${xScale.range()}`;
}
tooltip.style("display", "block").style("opacity", 0.9);

// Fonction pour mettre à jour la visualisation des gènes selon le zoom et la fenêtre
function updateVisualization() {
    const visibleWindow = [currentWindowStart, currentWindowStart + windowWidth / currentZoomLevel];
    
    // Filtrer les gènes qui sont dans la fenêtre visible actuelle
    const filteredGeneData = selectedGeneData.filter(d => {
        return d[1] >= visibleWindow[0] && d[1] <= visibleWindow[1];
    });
    // Créer ou mettre à jour les rectangles pour les gènes
    svg.selectAll("rect")
        .data(filteredGeneData)
        .join(
            enter => enter.append("rect")
                .attr("class", "gene")
                .attr("x", d => xScaleZoom(d[1])) // Position du gène sur l'échelle X
                .attr("y", 50)
                .attr("width", d => xScaleZoom(d[2] - d[1])*zoomScaleFactor) // Largeur du gène selon le zoom
                .attr("height", 50)
                .on("mouseover", (event, d) => {
                    tooltip.style("display", "block")
                        .html(`<strong>${d[0]}</strong><br>Start: ${d[1]}, End: ${d[2]}`)
                        .style("left", `${event.pageX + 10}px`)
                        .style("top", (event.pageY + 10) + "px");
                })
                .on("mousemove", (event) => {
                    tooltip.style("left", (event.pageX + 10) + "px")
                        .style("top", (event.pageY + 10) + "px");
                })
                .on("mouseout", () => {
                    tooltip.style("display", "none");
                })
                .on("click", (event, d) => {
                    const geneID = d[0];
                    const url = `/gene_protein/${geneID}`;
                    window.location.href = url;
                }),
                update => update
                .attr("x", d => (d[1] - currentWindowStart) / currentZoomLevel)
                .attr("width", d => (d[2] - d[1]) / currentZoomLevel)
        );
    // Mise à jour de l'axe X
    const xAxis = d3.axisBottom(xScaleZoom).ticks(10);
    svg.select("g.x-axis")
        .attr("transform", `translate(0, ${height - 50})`)
        .call(xAxis);
    updateScaleDisplay();
}
//  Initialiser l'affichage avec la première valeur du slider
updateVisualization(slider.value);