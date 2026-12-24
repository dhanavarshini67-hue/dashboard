let foodData = [];
let priceChart, comparisonChart, inflationChart;

async function loadDashboard() {
    try {
        const [dataResponse, summaryResponse] =
            await Promise.all([
                fetch("/api/data"),
                fetch("/api/summary")
            ]);

        if (!dataResponse.ok || !summaryResponse.ok) {
            throw new Error("Unable to load dashboard data");
        }

        foodData = await dataResponse.json();

        const summary = await summaryResponse.json();

        // Update dashboard cards
        document.getElementById("totalFoods").textContent =
            summary.total_foods;

        document.getElementById("averagePrice").textContent =
            summary.average_price.toFixed(2);

        document.getElementById("inflationRate").textContent =
            summary.average_yoy_change !== null?
            summary.average_yoy_change.tofixed(2) + "%"
                :"-";
        document.getElementById("latestMonth").textContent =
            summary.latest_month;

        // Populate food dropdown
        const foods = [...new Set(
            foodData.map(item => item.Food)
        )].sort();

        const dropdown = document.getElementById("foodFilter");

        foods.forEach(food => {
            const option = document.createElement("option");
            option.value = food;
            option.textContent = food;
            dropdown.appendChild(option);
        });

        // Initial charts
        updateCharts("all");

        // Filter charts
        dropdown.addEventListener("change", function () {
            updateCharts(this.value);
        });

    } catch (error) {
        console.error(error);
        alert("Dashboard data could not be loaded.");
    }
}

function updateCharts(selectedFood) {

    const filtered = selectedFood === "all"
        ? foodData
        : foodData.filter(item => item.Food === selectedFood);

    const months = [...new Set(
        filtered.map(item => item.Month)
    )].sort();

    const foods = selectedFood === "all"
        ? [...new Set(filtered.map(item => item.Food))].slice(0, 5)
        : [selectedFood];

    // Price trend chart
    const priceDatasets = foods.map(food => ({
        label: food,
        data: months.map(month => {
            const record = filtered.find(
                item => item.Month === month &&
                        item.Food === food
            );

            return record ? record.Price : null;
        }),
        borderWidth: 2,
        tension: 0.3,
        spanGaps: true
    }));

    if (priceChart) priceChart.destroy();

    priceChart = new Chart(
        document.getElementById("priceChart"), {
            type: "line",
            data: {
                labels: months,
                datasets: priceDatasets
            },
            options: {
                responsive: true,
                maintainAspectRatio: true,
                plugins: {
                    legend: { position: "bottom" }
                },
                scales: {
                    y: {
                        beginAtZero: false,
                        title: {
                            display: true,
                            text: "Average Price"
                        }
                    }
                }
            }
        }
    );

    // Latest price comparison
    const latestMonth = months[months.length - 1];

    const latestRecords = filtered.filter(
        item => item.Month === latestMonth
    );

    if (comparisonChart) comparisonChart.destroy();

    comparisonChart = new Chart(
        document.getElementById("comparisonChart"), {
            type: "bar",
            data: {
                labels: latestRecords.map(item => item.Food),
                datasets: [{
                    label: "Average Food Price",
                    data: latestRecords.map(item => item.Price),
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                plugins: {
                    legend: { display: false }
                }
            }
        }
    );

    // Inflation / YoY change chart
    const inflationRecords = latestRecords.filter(
        item => item.YoY_Change !== null
    );

    if (inflationChart) inflationChart.destroy();

    inflationChart = new Chart(
        document.getElementById("inflationChart"), {
            type: "bar",
            data: {
                labels: inflationRecords.map(item => item.Food),
                datasets: [{
                    label: "Year-over-Year Change (%)",
                    data: inflationRecords.map(
                        item => item.YoY_Change
                    ),
                    borderWidth: 1
                }]
            },
            options: {
                responsive: true,
                scales: {
                    y: {
                        title: {
                            display: true,
                            text: "Percentage Change (%)"
                        }
                    }
                }
            }
        }
    );
}

loadDashboard();