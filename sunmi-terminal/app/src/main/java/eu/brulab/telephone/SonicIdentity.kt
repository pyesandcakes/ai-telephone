package eu.brulab.telephone

import android.app.AlertDialog
import android.content.Context
import android.content.SharedPreferences
import android.media.AudioAttributes
import android.media.SoundPool
import android.os.Handler
import android.os.Looper
import android.os.SystemClock
import android.util.Log
import android.widget.Button
import android.widget.LinearLayout
import android.widget.SeekBar
import android.widget.Switch
import android.widget.TextView

/** Owns app sounds only. Never changes scanner configuration, system volume, or audio focus. */
class SonicIdentity(private val context: Context, private val prefs: SharedPreferences) {
    enum class Cue(val resource: Int, val duration: Long, val priority: Int) {
        SESSION(R.raw.session_retrieved,224,2), SELECT(R.raw.image_selected,44,1), COMPLETE(R.raw.printing_complete,516,3)
    }
    private val main = Handler(Looper.getMainLooper())
    private val pool = SoundPool.Builder().setMaxStreams(1).setAudioAttributes(
        AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ASSISTANCE_SONIFICATION)
            .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build()).build()
    private val samples = mutableMapOf<Cue,Int>()
    private val ready = mutableSetOf<Int>()
    private val gate = PlaybackGate()
    private var active = false
    private var released = false
    private var stream = 0
    private var previewSequence = 0L

    init {
        pool.setOnLoadCompleteListener { _, id, status ->
            main.post {
                if (!released && status == 0) ready.add(id)
                if (BuildConfig.DEBUG) Log.d("DebrisAudio","load id=$id status=$status ready=${ready.size}/3")
            }
        }
        Cue.values().forEach { samples[it] = pool.load(context,it.resource,1) }
    }

    fun resume() { active = true }
    fun pause() { active = false; stop() }
    private fun stop() { if (stream != 0) pool.stop(stream); stream = 0; gate.stop() }
    fun release() { if (released) return; pause(); released = true; ready.clear(); pool.release() }

    /** Called on main. No queue: missed/loading/background cues never play later. */
    fun play(cue: Cue, event: String) {
        if (released || !active || !prefs.getBoolean("sound_enabled",true)) return
        val volume = prefs.getInt("sound_volume",65).coerceIn(0,100)/100f
        if (volume == 0f) return
        val id = samples[cue] ?: return
        if (!ready.contains(id)) return
        val now = SystemClock.elapsedRealtime()
        val key = "${cue.name}:$event"
        if (!gate.allows(key,cue.priority,now)) return
        stop()
        val played = pool.play(id,volume,volume,cue.priority,0,1f)
        if (played == 0) return
        stream = played
        gate.played(key,cue.priority,now,cue.duration)
        if (BuildConfig.DEBUG) Log.d("DebrisAudio","play cue=${cue.name} duration=${cue.duration} volume=${(volume*100).toInt()}")
    }

    fun settings() {
        val layout = LinearLayout(context).apply { orientation = LinearLayout.VERTICAL; setPadding(30,10,30,10) }
        val enabled = Switch(context).apply { text = "Application sounds"; isChecked = prefs.getBoolean("sound_enabled",true) }
        val level = TextView(context)
        val volume = SeekBar(context).apply { max = 100; progress = prefs.getInt("sound_volume",65).coerceIn(0,100) }
        fun describe() { level.text = "Sound volume: ${volume.progress}%"; volume.isEnabled = enabled.isChecked }
        layout.addView(enabled); layout.addView(level); layout.addView(volume)
        enabled.setOnCheckedChangeListener { _, value -> prefs.edit().putBoolean("sound_enabled",value).apply(); if (!value) stop(); describe() }
        volume.setOnSeekBarChangeListener(object : SeekBar.OnSeekBarChangeListener {
            override fun onProgressChanged(bar: SeekBar, progress: Int, fromUser: Boolean) {
                if (fromUser) { prefs.edit().putInt("sound_volume",progress).apply(); if (stream!=0) pool.setVolume(stream,progress/100f,progress/100f) }
                describe()
            }
            override fun onStartTrackingTouch(bar: SeekBar) { }
            override fun onStopTrackingTouch(bar: SeekBar) { }
        })
        describe()
        listOf("Session retrieved" to Cue.SESSION,"Image selected" to Cue.SELECT,"Printing complete" to Cue.COMPLETE).forEach { (label,cue) ->
            layout.addView(Button(context).apply { text = "Preview: $label"; setOnClickListener { play(cue,"preview:${++previewSequence}") } })
        }
        layout.addView(TextView(context).apply { text = "Controls application sounds only. Scanner beep is unchanged. Android system sound volume also applies." })
        AlertDialog.Builder(context).setTitle("Sound settings").setView(layout).setPositiveButton("Done",null).show()
    }
}
