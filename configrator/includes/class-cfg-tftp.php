<?php
/**
 * سرور TFTP موقت (UDP) برای انتقال دوطرفه فایل با کلاینت tftp مودم.
 *
 * در چرخه همان درخواست PHP اجرا می‌شود؛ مودم با دستور `tftp -p/-g` به این سرور وصل می‌شود.
 * پورت پیش‌فرض 1069 (بدون نیاز به دسترسی root روی لینوکس؛ busybox tftp پورت دلخواه می‌پذیرد).
 *
 * @package configrator
 */

if ( ! defined( 'ABSPATH' ) ) {
	exit;
}

class Configrator_Tftp {

	const OPCODE_RRQ = 1;
	const OPCODE_WRQ = 2;
	const OPCODE_DATA = 3;
	const OPCODE_ACK  = 4;
	const OPCODE_ERR  = 5;

	const BLOCK_SIZE = 512;

	/** @var resource|null سوکت UDP متصل‌شده */
	private $sock;

	/** @var int پورت متصل‌شده */
	private $port = 0;

	/** @var string آدرس کلاینت فعلی "ip:port" */
	private $peer = '';

	/** @var string|null|null حالت انتقال جاری: 'recv'|'send' */
	private $mode = null;

	/** @var int شماره بلاک مورد انتظار */
	private $block = 0;

	/** @var resource|null فایل خروجی برای حالت recv */
	private $fh = null;

	/** @var string محتوای ارسالی برای حالت send */
	private $send_data = '';

	/** @var bool تکمیل انتقال جاری */
	private $done = false;

	/** @var int تعداد بایت‌های منتقل‌شده */
	private $bytes = 0;

	/** @var string آخرین خطا */
	private $error = '';

	/**
	 * اتصال به پورت UDP.
	 *
	 * @param int $port پورت.
	 * @throws RuntimeException در صورت عدم امکان bind.
	 */
	public function bind( $port ) {
		$sock = @stream_socket_server( 'udp://0.0.0.0:' . (int) $port, $errno, $errstr, STREAM_SERVER_BIND );
		if ( ! $sock ) {
			throw new RuntimeException( "tftp: bind udp:{$port} failed ({$errno}): {$errstr}" );
		}
		stream_set_timeout( $sock, 0, 200000 );
		$this->sock = $sock;
		$this->port = (int) $port;
	}

	public function stop() {
		if ( is_resource( $this->sock ) ) {
			fclose( $this->sock );
		}
		$this->sock = null;
		$this->reset();
	}

	private function reset() {
		$this->peer  = '';
		$this->mode  = null;
		$this->block = 0;
		$this->done  = false;
		$this->bytes = 0;
		$this->error = '';
		if ( is_resource( $this->fh ) ) {
			fclose( $this->fh );
			$this->fh = null;
		}
		$this->send_data = '';
	}

	/**
	 * سرویس‌دهی بسته‌ها به مدت مشخص؛ یک انتقال کامل را مدیریت می‌کند.
	 *
	 * @param float   $seconds  مدت سرویس‌دهی.
	 * @param string  $mode     انتظار: 'recv' (WRQ از مودم) یا 'send' (RRQ از مودم).
	 * @param string  $dest_path مسیر ذخیره (recv) یا منبع ارسال (send).
	 * @param string  $remote_name نام فایل مورد انتظار در درخواست (اختیاری؛ خالی = بی‌اهمیت).
	 * @return bool تکمیل موفق انتقال.
	 */
	public function transfer( $seconds, $mode, $dest_path, $remote_name = '' ) {
		if ( ! is_resource( $this->sock ) ) {
			$this->error = 'tftp: not bound';
			return false;
		}
		$this->reset();
		$this->mode = $mode;
		if ( 'recv' === $mode ) {
			$this->fh = @fopen( $dest_path, 'wb' );
			if ( ! $this->fh ) {
				$this->error = 'tftp: cannot open dest ' . $dest_path;
				return false;
			}
		} else {
			if ( ! is_readable( $dest_path ) ) {
				$this->error = 'tftp: cannot read source ' . $dest_path;
				return false;
			}
			$this->send_data = file_get_contents( $dest_path );
		}
		$end = microtime( true ) + $seconds;
		while ( microtime( true ) < $end ) {
			$r = array( $this->sock );
			$w = null; $e = null;
			$sec  = 0;
			$usec = 150000;
			$n    = @stream_select( $r, $w, $e, $sec, $usec );
			if ( false === $n ) {
				continue;
			}
			if ( 0 === $n ) {
				// تایم‌اوت کوتاه؛ اگر انتقال شروع شده و داده‌ای نرسید، ادامه با re-ack در بخش بعدی.
				continue;
			}
			$raw  = stream_socket_recvfrom( $this->sock, 4096, 0, $from );
			if ( '' === $raw || false === $raw ) {
				continue;
			}
			if ( '' === $this->peer ) {
				$this->peer = $from;
			} elseif ( $from !== $this->peer ) {
				continue; // بسته از کلاینت دیگر.
			}
			if ( $this->handle_packet( $raw, $remote_name ) ) {
				return true; // انتقال کامل شد.
			}
			if ( '' !== $this->error ) {
				return false;
			}
		}
		if ( ! $this->done ) {
			$this->error = '' === $this->peer ? 'tftp: no request from modem (timeout)' : 'tftp: transfer stalled (timeout)';
		}
		return $this->done;
	}

	/**
	 * پردازش یک بسته TFTP.
	 *
	 * @param string $raw بسته خام.
	 * @param string $remote_name نام فایل مورد انتظار.
	 * @return bool پایان انتقال.
	 */
	private function handle_packet( $raw, $remote_name ) {
		if ( strlen( $raw ) < 4 ) {
			return false;
		}
		$op = unpack( 'n', substr( $raw, 0, 2 ) )[1];
		if ( self::OPCODE_WRQ === $op ) {
			if ( 'recv' !== $this->mode ) {
				$this->send_error( 'unexpected WRQ' );
				return false;
			}
			$parts = explode( "\x00", substr( $raw, 2 ) );
			$name  = isset( $parts[0] ) ? $parts[0] : '';
			if ( '' !== $remote_name && $name !== $remote_name ) {
				$this->send_error( 'unexpected file: ' . $name );
				return false;
			}
			$this->block = 0;
			$this->send_ack( 0 );
			return false;
		}
		if ( self::OPCODE_RRQ === $op ) {
			$parts = explode( "\x00", substr( $raw, 2 ) );
			$name  = isset( $parts[0] ) ? $parts[0] : '';
			if ( '' !== $remote_name && $name !== $remote_name ) {
				$this->send_error( 'unexpected file: ' . $name );
				return false;
			}
			// ارسال بلاک اول (بلاک 1).
			$this->block = 1;
			$this->send_data_block();
			return false;
		}
		if ( self::OPCODE_DATA === $op ) {
			$blk  = unpack( 'n', substr( $raw, 2, 2 ) )[1];
			$data = substr( $raw, 4 );
			if ( $blk === ( $this->block + 1 ) % 65536 || ( 0 === $this->block && 1 === $blk ) ) {
				$this->block = $blk;
				fwrite( $this->fh, $data );
				$this->bytes += strlen( $data );
				$this->send_ack( $blk );
				if ( strlen( $data ) < self::BLOCK_SIZE ) {
					$this->done = true;
					return true;
				}
			} else {
				// بسته تکراری؛ دوباره ACK همان بلاک قبلی.
				$this->send_ack( $this->block );
			}
			return false;
		}
		if ( self::OPCODE_ACK === $op ) {
			$blk = unpack( 'n', substr( $raw, 2, 2 ) )[1];
			if ( $blk === $this->block ) {
				if ( $this->block * self::BLOCK_SIZE >= strlen( $this->send_data ) ) {
					$this->done = true;
					return true;
				}
				$this->block++;
				$this->send_data_block();
			}
			return false;
		}
		if ( self::OPCODE_ERR === $op ) {
			$msg = substr( $raw, 4 );
			$this->error = 'tftp: remote error: ' . str_replace( "\x00", '', $msg );
			return false;
		}
		return false;
	}

	private function send_ack( $block ) {
		stream_socket_sendto( $this->sock, pack( 'nn', self::OPCODE_ACK, $block ), 0, $this->peer );
	}

	private function send_data_block() {
		$offset = ( $this->block - 1 ) * self::BLOCK_SIZE;
		$chunk  = substr( $this->send_data, $offset, self::BLOCK_SIZE );
		stream_socket_sendto( $this->sock, pack( 'nn', self::OPCODE_DATA, $this->block ) . $chunk, 0, $this->peer );
	}

	private function send_error( $msg ) {
		stream_socket_sendto( $this->sock, pack( 'nn', self::OPCODE_ERR, 0 ) . $msg . "\x00", 0, $this->peer );
		$this->error = 'tftp: ' . $msg;
	}

	public function is_done() {
		return $this->done;
	}

	public function received_bytes() {
		return $this->bytes;
	}

	public function get_error() {
		return $this->error;
	}

	public function get_peer() {
		return $this->peer;
	}
}
