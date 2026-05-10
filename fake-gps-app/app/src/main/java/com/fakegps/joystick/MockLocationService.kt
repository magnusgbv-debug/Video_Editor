package com.fakegps.joystick

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Intent
import android.location.Location
import android.location.LocationManager
import android.location.provider.ProviderProperties
import android.os.Binder
import android.os.Build
import android.os.IBinder
import android.os.SystemClock
import androidx.core.app.NotificationCompat
import kotlinx.coroutines.*

class MockLocationService : Service() {

    companion object {
        const val CHANNEL_ID = "fake_gps_channel"
        const val NOTIFICATION_ID = 1
        private const val UPDATE_INTERVAL_MS = 100L
    }

    private val binder = LocalBinder()
    private lateinit var locationManager: LocationManager
    private var serviceScope = CoroutineScope(Dispatchers.IO + SupervisorJob())

    var currentLat = 59.9139   // Oslo default
    var currentLon = 10.7522
    var speed = 5.0f           // meters per second (~18 km/h walking fast)
    var isRunning = false
        private set

    inner class LocalBinder : Binder() {
        fun getService(): MockLocationService = this@MockLocationService
    }

    override fun onCreate() {
        super.onCreate()
        locationManager = getSystemService(LOCATION_SERVICE) as LocationManager
        createNotificationChannel()
        setupMockProvider()
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        startForeground(NOTIFICATION_ID, buildNotification())
        startPublishing()
        return START_STICKY
    }

    override fun onBind(intent: Intent): IBinder = binder

    override fun onDestroy() {
        stopPublishing()
        removeMockProvider()
        super.onDestroy()
    }

    fun moveTo(lat: Double, lon: Double) {
        currentLat = lat
        currentLon = lon
    }

    fun nudge(dLat: Double, dLon: Double) {
        currentLat += dLat
        currentLon += dLon
    }

    private fun startPublishing() {
        isRunning = true
        serviceScope.launch {
            while (isActive) {
                pushLocation(currentLat, currentLon)
                delay(UPDATE_INTERVAL_MS)
            }
        }
    }

    private fun stopPublishing() {
        isRunning = false
        serviceScope.cancel()
    }

    private fun pushLocation(lat: Double, lon: Double) {
        val loc = Location(LocationManager.GPS_PROVIDER).apply {
            latitude = lat
            longitude = lon
            altitude = 0.0
            accuracy = 1.0f
            speed = this@MockLocationService.speed
            time = System.currentTimeMillis()
            elapsedRealtimeNanos = SystemClock.elapsedRealtimeNanos()
        }
        try {
            locationManager.setTestProviderLocation(LocationManager.GPS_PROVIDER, loc)
            locationManager.setTestProviderLocation(LocationManager.NETWORK_PROVIDER, loc)
        } catch (_: Exception) {}
    }

    private fun setupMockProvider() {
        try {
            locationManager.removeTestProvider(LocationManager.GPS_PROVIDER)
        } catch (_: Exception) {}
        try {
            locationManager.removeTestProvider(LocationManager.NETWORK_PROVIDER)
        } catch (_: Exception) {}

        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
            val props = ProviderProperties.Builder()
                .setHasAltitudeSupport(true)
                .setHasSpeedSupport(true)
                .setHasBearingSupport(true)
                .setPowerUsage(ProviderProperties.POWER_USAGE_LOW)
                .setAccuracy(ProviderProperties.ACCURACY_FINE)
                .build()
            locationManager.addTestProvider(LocationManager.GPS_PROVIDER, false, false, false,
                false, true, true, true, props)
            locationManager.addTestProvider(LocationManager.NETWORK_PROVIDER, false, false, false,
                false, true, true, true, props)
        } else {
            @Suppress("DEPRECATION")
            locationManager.addTestProvider(LocationManager.GPS_PROVIDER, false, false, false,
                false, true, true, true, 1, 1)
            @Suppress("DEPRECATION")
            locationManager.addTestProvider(LocationManager.NETWORK_PROVIDER, false, false, false,
                false, true, true, true, 1, 1)
        }

        locationManager.setTestProviderEnabled(LocationManager.GPS_PROVIDER, true)
        locationManager.setTestProviderEnabled(LocationManager.NETWORK_PROVIDER, true)
    }

    private fun removeMockProvider() {
        try {
            locationManager.setTestProviderEnabled(LocationManager.GPS_PROVIDER, false)
            locationManager.removeTestProvider(LocationManager.GPS_PROVIDER)
        } catch (_: Exception) {}
        try {
            locationManager.setTestProviderEnabled(LocationManager.NETWORK_PROVIDER, false)
            locationManager.removeTestProvider(LocationManager.NETWORK_PROVIDER)
        } catch (_: Exception) {}
    }

    private fun createNotificationChannel() {
        val channel = NotificationChannel(
            CHANNEL_ID,
            "Fake GPS",
            NotificationManager.IMPORTANCE_LOW
        ).apply { description = "GPS spoofing active" }
        val nm = getSystemService(NotificationManager::class.java)
        nm.createNotificationChannel(channel)
    }

    private fun buildNotification(): Notification =
        NotificationCompat.Builder(this, CHANNEL_ID)
            .setContentTitle("Fake GPS aktiv")
            .setContentText("Joystick-GPS kjører i bakgrunnen")
            .setSmallIcon(android.R.drawable.ic_menu_mylocation)
            .setOngoing(true)
            .build()
}
