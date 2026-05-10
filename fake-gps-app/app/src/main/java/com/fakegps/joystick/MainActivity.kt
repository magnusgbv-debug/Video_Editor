package com.fakegps.joystick

import android.Manifest
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.ServiceConnection
import android.content.pm.PackageManager
import android.location.LocationManager
import android.os.Build
import android.os.Bundle
import android.os.IBinder
import android.view.inputmethod.EditorInfo
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import com.fakegps.joystick.databinding.ActivityMainBinding
import kotlinx.coroutines.*
import org.osmdroid.config.Configuration
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.overlay.Marker
import kotlin.math.*

class MainActivity : AppCompatActivity() {

    private lateinit var binding: ActivityMainBinding
    private var mockService: MockLocationService? = null
    private var serviceBound = false
    private var marker: Marker? = null
    private var joystickJob: Job? = null
    private val mainScope = CoroutineScope(Dispatchers.Main + SupervisorJob())

    // degrees per second at full joystick deflection (~5 m/s walking speed)
    private val SPEED_DEG_PER_SEC = 0.000045

    private val serviceConnection = object : ServiceConnection {
        override fun onServiceConnected(name: ComponentName, binder: IBinder) {
            mockService = (binder as MockLocationService.LocalBinder).getService()
            serviceBound = true
            updateStatusUI(true)
        }
        override fun onServiceDisconnected(name: ComponentName) {
            mockService = null
            serviceBound = false
            updateStatusUI(false)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        Configuration.getInstance().userAgentValue = packageName
        binding = ActivityMainBinding.inflate(layoutInflater)
        setContentView(binding.root)

        setupMap()
        setupJoystick()
        setupButtons()
        checkPermissions()
    }

    private fun setupMap() {
        binding.map.apply {
            setTileSource(TileSourceFactory.MAPNIK)
            setMultiTouchControls(true)
            controller.setZoom(16.0)
            controller.setCenter(GeoPoint(59.9139, 10.7522))
        }

        binding.map.overlays.add(object : org.osmdroid.views.overlay.Overlay() {
            override fun onSingleTapConfirmed(
                e: android.view.MotionEvent,
                mapView: org.osmdroid.views.MapView
            ): Boolean {
                val proj = mapView.projection
                val gp = proj.fromPixels(e.x.toInt(), e.y.toInt()) as GeoPoint
                teleportTo(gp.latitude, gp.longitude)
                return true
            }
        })
    }

    private fun setupJoystick() {
        binding.joystick.moveListener = object : JoystickView.OnMoveListener {
            var angle = 0.0
            var strength = 0.0

            override fun onMove(angle: Double, strength: Double) {
                this.angle = angle
                this.strength = strength
                if (joystickJob == null || joystickJob?.isActive == false) {
                    joystickJob = mainScope.launch {
                        while (isActive) {
                            val service = mockService ?: break
                            val dLat = -sin(this@apply.angle) * this@apply.strength * SPEED_DEG_PER_SEC
                            val dLon =  cos(this@apply.angle) * this@apply.strength * SPEED_DEG_PER_SEC
                            service.nudge(dLat, dLon)
                            updateMarker(service.currentLat, service.currentLon)
                            delay(50)
                        }
                    }
                }
            }

            override fun onRelease() {
                joystickJob?.cancel()
                joystickJob = null
            }
        }
    }

    private fun setupButtons() {
        binding.btnToggle.setOnClickListener {
            if (serviceBound) {
                stopMockService()
            } else {
                startMockService()
            }
        }

        binding.btnCenter.setOnClickListener {
            val service = mockService ?: return@setOnClickListener
            binding.map.controller.animateTo(GeoPoint(service.currentLat, service.currentLon))
        }

        binding.etCoords.setOnEditorActionListener { _, actionId, _ ->
            if (actionId == EditorInfo.IME_ACTION_GO) {
                parseAndTeleport(binding.etCoords.text.toString())
                true
            } else false
        }

        binding.btnGo.setOnClickListener {
            parseAndTeleport(binding.etCoords.text.toString())
        }
    }

    private fun parseAndTeleport(input: String) {
        try {
            val parts = input.replace(",", " ").trim().split("\\s+".toRegex())
            if (parts.size >= 2) {
                val lat = parts[0].toDouble()
                val lon = parts[1].toDouble()
                if (lat in -90.0..90.0 && lon in -180.0..180.0) {
                    teleportTo(lat, lon)
                    return
                }
            }
            Toast.makeText(this, "Ugyldig koordinat. Bruk: 59.9139, 10.7522", Toast.LENGTH_SHORT).show()
        } catch (_: Exception) {
            Toast.makeText(this, "Skriv koordinater: lat, lon", Toast.LENGTH_SHORT).show()
        }
    }

    private fun teleportTo(lat: Double, lon: Double) {
        mockService?.moveTo(lat, lon)
        updateMarker(lat, lon)
        binding.map.controller.animateTo(GeoPoint(lat, lon))
        binding.tvCoords.text = "%.6f, %.6f".format(lat, lon)
    }

    private fun updateMarker(lat: Double, lon: Double) {
        val map = binding.map
        if (marker == null) {
            marker = Marker(map).apply {
                title = "Fake GPS"
                setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
            }
            map.overlays.add(marker)
        }
        marker!!.position = GeoPoint(lat, lon)
        map.invalidate()
        binding.tvCoords.text = "%.6f, %.6f".format(lat, lon)
    }

    private fun startMockService() {
        if (!isMockLocationAllowed()) {
            AlertDialog.Builder(this)
                .setTitle("Aktiver Mock Location")
                .setMessage(
                    "Gå til:\nInnstillinger → Utvikleralternativer → Velg app for falskt sted\n\n" +
                    "Velg «Fake GPS Joystick» og kom tilbake."
                )
                .setPositiveButton("OK", null)
                .show()
            return
        }
        val intent = Intent(this, MockLocationService::class.java)
        ContextCompat.startForegroundService(this, intent)
        bindService(intent, serviceConnection, Context.BIND_AUTO_CREATE)
    }

    private fun stopMockService() {
        if (serviceBound) {
            unbindService(serviceConnection)
            serviceBound = false
        }
        stopService(Intent(this, MockLocationService::class.java))
        mockService = null
        updateStatusUI(false)
    }

    private fun updateStatusUI(active: Boolean) {
        binding.btnToggle.text = if (active) "Stopp Fake GPS" else "Start Fake GPS"
        binding.btnToggle.setBackgroundColor(
            if (active) 0xFFE53935.toInt() else 0xFF43A047.toInt()
        )
        binding.tvStatus.text = if (active) "GPS-spoofing aktiv" else "Inaktiv"
    }

    private fun isMockLocationAllowed(): Boolean {
        val lm = getSystemService(LOCATION_SERVICE) as LocationManager
        return try {
            lm.addTestProvider(
                LocationManager.GPS_PROVIDER, false, false, false,
                false, true, true, true, 1, 1
            )
            lm.removeTestProvider(LocationManager.GPS_PROVIDER)
            true
        } catch (_: SecurityException) {
            false
        }
    }

    private fun checkPermissions() {
        val needed = mutableListOf<String>()
        if (ContextCompat.checkSelfPermission(this, Manifest.permission.ACCESS_FINE_LOCATION)
            != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.ACCESS_FINE_LOCATION)
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
            ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
            != PackageManager.PERMISSION_GRANTED) {
            needed.add(Manifest.permission.POST_NOTIFICATIONS)
        }
        if (needed.isNotEmpty()) {
            ActivityCompat.requestPermissions(this, needed.toTypedArray(), 1)
        }
    }

    override fun onResume() {
        super.onResume()
        binding.map.onResume()
    }

    override fun onPause() {
        super.onPause()
        binding.map.onPause()
    }

    override fun onDestroy() {
        mainScope.cancel()
        if (serviceBound) {
            unbindService(serviceConnection)
        }
        super.onDestroy()
    }
}
