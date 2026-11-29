const capture = document.querySelector("#capture-gps");
const feedback = document.querySelector("#gps-status");
const coordinates = ["latitude", "longitude", "location_accuracy_m"].map(
  (name) => document.querySelector("#id_" + name)
);
const manual = document.querySelector("#manual-location");

function fallback() {
  capture.disabled = false;
  manual.disabled = false;
  feedback.textContent = "GPS could not be captured. Enter the campus location manually; GPS is optional.";
}

manual.addEventListener("click", () => {
  coordinates.forEach((field) => { field.value = ""; });
  feedback.textContent = "GPS fields cleared. Enter the campus location to continue.";
  document.querySelector("#id_location").focus();
});

capture.addEventListener("click", () => {
  if (!window.isSecureContext || !navigator.geolocation) {
    fallback();
    return;
  }
  capture.disabled = true;
  manual.disabled = true;
  feedback.textContent = "Getting your location…";
  try {
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      coordinates[0].value = coords.latitude.toFixed(6);
      coordinates[1].value = coords.longitude.toFixed(6);
      coordinates[2].value = coords.accuracy.toFixed(2);
      feedback.textContent = "Approximate GPS coordinates added.";
      capture.disabled = false;
      manual.disabled = false;
    }, fallback, { timeout: 10000, maximumAge: 0 });
  } catch (error) {
    fallback();
  }
});
