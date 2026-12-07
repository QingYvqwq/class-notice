package com.classnotice.teacher.ui.home

import android.Manifest
import android.content.pm.PackageManager
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.view.PreviewView
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.zxing.BarcodeFormat
import com.google.zxing.BinaryBitmap
import com.google.zxing.ChecksumException
import com.google.zxing.DecodeHintType
import com.google.zxing.FormatException
import com.google.zxing.MultiFormatReader
import com.google.zxing.NotFoundException
import com.google.zxing.PlanarYUVLuminanceSource
import com.google.zxing.common.HybridBinarizer
import java.util.concurrent.Executors

/**
 * CameraX preview plus ZXing decoding for the classroom enrollment QR payload.
 * The paste fallback remains available when the device has no usable camera.
 */
@Composable
fun QrScannerPanel(
    onDecoded: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    val context = LocalContext.current
    val lifecycleOwner = LocalLifecycleOwner.current
    var granted by remember {
        mutableStateOf(
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) ==
                PackageManager.PERMISSION_GRANTED,
        )
    }
    var cameraError by remember { mutableStateOf<String?>(null) }
    val permissionLauncher = rememberLauncherForActivityResult(
        ActivityResultContracts.RequestPermission(),
    ) { accepted ->
        granted = accepted
        if (!accepted) {
            cameraError = "未授予摄像头权限，可以改为粘贴配对内容"
        }
    }

    LaunchedEffect(Unit) {
        if (!granted) {
            permissionLauncher.launch(Manifest.permission.CAMERA)
        }
    }

    Column(modifier = modifier, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        if (!granted) {
            Text("需要摄像头权限才能扫描教室端二维码。")
            OutlinedButton(onClick = { permissionLauncher.launch(Manifest.permission.CAMERA) }) {
                Text("允许使用摄像头")
            }
        } else {
            var previewView by remember { mutableStateOf<PreviewView?>(null) }
            AndroidView(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(240.dp),
                factory = { viewContext ->
                    PreviewView(viewContext).also { created ->
                        created.scaleType = PreviewView.ScaleType.FILL_CENTER
                        previewView = created
                    }
                },
            )
            DisposableEffect(previewView, granted) {
                val view = previewView
                if (view == null) {
                    onDispose { }
                } else {
                    val executor = Executors.newSingleThreadExecutor()
                    val mainExecutor = ContextCompat.getMainExecutor(context)
                    val providerFuture = ProcessCameraProvider.getInstance(context)
                    var provider: ProcessCameraProvider? = null
                    var analysis: ImageAnalysis? = null
                    providerFuture.addListener(
                        {
                            try {
                                provider = providerFuture.get()
                                val preview = Preview.Builder().build().also {
                                    it.setSurfaceProvider(view.surfaceProvider)
                                }
                                val analysisUseCase = ImageAnalysis.Builder()
                                    .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
                                    .build()
                                    .also { useCase ->
                                        useCase.setAnalyzer(
                                            executor,
                                            QrAnalyzer { value ->
                                                mainExecutor.execute { onDecoded(value) }
                                            },
                                        )
                                    }
                                analysis = analysisUseCase
                                provider?.unbindAll()
                                provider?.bindToLifecycle(
                                    lifecycleOwner,
                                    CameraSelector.DEFAULT_BACK_CAMERA,
                                    preview,
                                    analysisUseCase,
                                )
                            } catch (error: Exception) {
                                cameraError = "无法启动摄像头：${error.message ?: "未知错误"}"
                            }
                        },
                        mainExecutor,
                    )
                    onDispose {
                        analysis?.clearAnalyzer()
                        provider?.unbindAll()
                        executor.shutdown()
                    }
                }
            }
        }
        cameraError?.let { Text(it) }
        Text(
            modifier = Modifier.padding(top = 2.dp),
            text = "将教室端二维码放入取景框，识别后会自动填入下方配对内容。",
        )
    }
}

private class QrAnalyzer(
    private val onDecoded: (String) -> Unit,
) : ImageAnalysis.Analyzer {
    private val reader = MultiFormatReader().apply {
        setHints(
            mapOf(
                DecodeHintType.POSSIBLE_FORMATS to listOf(BarcodeFormat.QR_CODE),
                DecodeHintType.TRY_HARDER to true,
            ),
        )
    }
    @Volatile
    private var handled = false

    override fun analyze(image: ImageProxy) {
        if (handled) {
            image.close()
            return
        }
        try {
            val plane = image.planes[0]
            val width = image.width
            val height = image.height
            val rowStride = plane.rowStride
            val pixelStride = plane.pixelStride
            if (pixelStride != 1) {
                return
            }
            val data = ByteArray(width * height)
            val buffer = plane.buffer
            if (rowStride == width) {
                buffer.get(data, 0, data.size)
            } else {
                for (row in 0 until height) {
                    buffer.position(row * rowStride)
                    buffer.get(data, row * width, width)
                }
            }
            val source = PlanarYUVLuminanceSource(
                data,
                width,
                height,
                0,
                0,
                width,
                height,
                false,
            )
            val result = reader.decode(BinaryBitmap(HybridBinarizer(source)))
            val text = result.text
            if (!text.isNullOrBlank()) {
                handled = true
                onDecoded(text)
            }
        } catch (_: NotFoundException) {
            // No QR code in this frame.
        } catch (_: ChecksumException) {
            // Ignore damaged frame.
        } catch (_: FormatException) {
            // Ignore malformed frame.
        } finally {
            reader.reset()
            image.close()
        }
    }
}
